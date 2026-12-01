package io.zerohop.triage.workflow;

import io.zerohop.triage.admin.AuditedSettingsService;
import io.zerohop.triage.common.ApiException;
import io.zerohop.triage.events.EventRecorder;
import io.zerohop.triage.people.Person;
import io.zerohop.triage.taxonomy.Intent;
import io.zerohop.triage.taxonomy.Taxonomy;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Comparator;
import java.util.EnumSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

/**
 * Team queue order (size-aware for the treatment arm with an SLA guard, FIFO for control; see {@link QueueOrder}) and the
 * race-safe "Take next".
 */
@Service
public class QueueService {
    static final int MAX_ATTEMPTS = 5;

    private final TicketRepository tickets;
    private final AuditedSettingsService settings;
    private final Taxonomy taxonomy;
    private final EventRecorder events;
    private final TransactionTemplate newTx;
    private final org.springframework.jdbc.core.JdbcTemplate jdbc;
    private final Clock clock;
    private final Duration guard;

    public QueueService(TicketRepository tickets, AuditedSettingsService settings, Taxonomy taxonomy, EventRecorder events,
                        PlatformTransactionManager txManager, org.springframework.jdbc.core.JdbcTemplate jdbc, Clock clock,
                        @Value("${zerohop.queue.guard:PT8H}") Duration guard) {
        this.tickets = tickets;
        this.settings = settings;
        this.taxonomy = taxonomy;
        this.events = events;
        this.newTx = new TransactionTemplate(txManager);
        this.newTx.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);
        this.jdbc = jdbc;
        this.clock = clock;
        this.guard = guard;
    }

    public QueueOrder.Policy policy() {
        return "fifo".equals(settings.queuePolicy()) ? QueueOrder.Policy.FIFO : QueueOrder.Policy.SIZE_AWARE;
    }

    /** Reads the learned values once, for list screens. */
    public java.util.function.Function<String, Double> expectedWorkLookup() {
        Map<String, Double> learned = settings.expectedWork();
        return intent -> intent != null && learned.containsKey(intent) ? learned.get(intent)
                : taxonomy.findIntent(intent).map(Intent::expectedWorkH).orElse(null);
    }

    /** Expected hands-on hours for an intent: learned value if any, else the taxonomy's starting estimate. */
    public double expectedWorkH(String intent) {
        return work(intent, settings.expectedWork());
    }

    /** Orders tickets: claimable (QUEUED) ones in dispatch order first, then the rest oldest first. */
    public List<Ticket> order(List<Ticket> list) {
        Map<String, Double> learned = settings.expectedWork();
        QueueOrder.Policy policy = policy();
        Instant now = clock.instant();
        List<QueueOrder.Item> queued = list.stream().filter(t -> t.getStatus() == TicketStatus.QUEUED).map(t -> item(t, learned)).toList();
        Map<Long, Ticket> byId = list.stream().collect(java.util.stream.Collectors.toMap(Ticket::getId, t -> t));
        List<Ticket> head = QueueOrder.dispatch(queued, policy, guard, now).stream().map(i -> byId.get(i.id())).toList();
        List<Ticket> rest = list.stream().filter(t -> t.getStatus() != TicketStatus.QUEUED)
                .sorted(Comparator.comparingInt(Ticket::getPriority).thenComparing(Ticket::getCreatedAt)).toList();
        return java.util.stream.Stream.concat(head.stream(), rest.stream()).toList();
    }

    /**
     * Position (0-based) of a ticket in its team's line under the active order, from a five-column query (no entity
     * loading): used for the ETA on every status change and every employee view.
     */
    public int positionOf(Ticket t) {
        Map<String, Double> learned = settings.expectedWork();
        List<QueueOrder.Item> items = jdbc.query("select id, arm, priority, created_at, intent from tickets where team = ? and status = ?",
                (rs, i) -> new QueueOrder.Item(rs.getLong(1), io.zerohop.triage.routing.Arm.fromDb(rs.getString(2)), rs.getInt(3),
                        rs.getObject(4, java.time.OffsetDateTime.class).toInstant(), work(rs.getString(5), learned)),
                t.getTeam(), t.getStatus().db());
        QueueOrder.Policy policy = t.getStatus() == TicketStatus.QUEUED ? policy() : QueueOrder.Policy.FIFO;
        List<QueueOrder.Item> line = QueueOrder.dispatch(items, policy, guard, clock.instant());
        for (int i = 0; i < line.size(); i++) {
            if (line.get(i).id() == t.getId()) {
                return i;
            }
        }
        return line.size();
    }

    /** Claims the top ticket the agent may take (unassigned or already theirs). Two agents never get the same ticket. */
    public Ticket takeNext(Person agent) {
        if (!agent.hasRole(Person.AGENT) || agent.getTeam() == null) {
            throw ApiException.forbidden("Take next is for support analysts in resolver teams");
        }
        for (int attempt = 0; attempt < MAX_ATTEMPTS; attempt++) {
            List<Ticket> candidates = order(tickets.findByTeamAndStatusIn(agent.getTeam(), EnumSet.of(TicketStatus.QUEUED)).stream()
                    .filter(t -> t.getAssigneeId() == null || t.getAssigneeId().equals(agent.getId())).toList());
            if (candidates.isEmpty()) {
                throw ApiException.notFound("Nothing waiting in your team's queue");
            }
            for (Ticket c : candidates) {
                Optional<Ticket> claimed = tryClaim(c, agent);
                if (claimed.isPresent()) {
                    return claimed.get();
                }
            }
        }
        throw ApiException.conflict("The queue is changing quickly; try again");
    }

    private Optional<Ticket> tryClaim(Ticket candidate, Person agent) {
        return newTx.execute(status -> {
            Instant now = clock.instant();
            int n = tickets.claimIfUnchanged(candidate.getId(), candidate.getVersion(), agent.getId(), now, TicketStatus.QUEUED,
                    TicketStatus.IN_PROGRESS);
            if (n != 1) {
                return Optional.<Ticket>empty();
            }
            Ticket t = tickets.findById(candidate.getId()).orElseThrow();
            t.rememberQueuedBeforeClaim();
            events.record(t, agent.getId(), "claimed", Map.of("assigneeId", agent.getId(), "via", "take_next",
                    "expectedWorkH", expectedWorkH(t.getIntent())));
            return Optional.of(t);
        });
    }

    private QueueOrder.Item item(Ticket t, Map<String, Double> learned) {
        return new QueueOrder.Item(t.getId(), t.getArm(), t.getPriority(), t.getCreatedAt(), work(t.getIntent(), learned));
    }

    /** Learned value, else the taxonomy estimate, else the largest estimate (unknown intent = treat as a big job). */
    private double work(String intent, Map<String, Double> learned) {
        if (intent != null && learned.containsKey(intent)) {
            return learned.get(intent);
        }
        return taxonomy.findIntent(intent).map(Intent::expectedWorkH)
                .orElse(taxonomy.intents().stream().mapToDouble(Intent::expectedWorkH).max().orElse(2.0));
    }
}
