package io.zerohop.triage.workflow;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.EnumSet;
import java.util.List;
import java.util.Optional;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Proactive ETA for the employee: now + (position in the team queue under the active order ÷ the team's throughput,
 * tickets resolved per hour over the trailing 7 days) + the ticket's expected work. No throughput yet → a plain
 * "within 1 working day". Fewer "any update?" chasers is the point (doc 05, M3).
 */
@Service
public class EtaService {
    static final Duration THROUGHPUT_WINDOW = Duration.ofDays(7);
    static final String FALLBACK = "within 1 working day";

    public record Eta(Instant at, String text) {
    }

    private final TicketRepository tickets;
    private final QueueService queue;
    private final Clock clock;

    public EtaService(TicketRepository tickets, QueueService queue, Clock clock) {
        this.tickets = tickets;
        this.queue = queue;
        this.clock = clock;
    }

    /** Pure: ETA from queue position, throughput (tickets/hour) and expected work (hours); null when throughput is 0. */
    static Instant etaAt(Instant now, int position, double throughputPerHour, double workH) {
        if (throughputPerHour <= 0) {
            return null;
        }
        double hours = position / throughputPerHour + workH;
        return now.plus(Duration.ofMinutes(Math.round(hours * 60)));
    }

    @Transactional(readOnly = true)
    public Optional<Eta> eta(Ticket t) {
        Instant now = clock.instant();
        double work = queue.expectedWorkH(t.getIntent());
        return switch (t.getStatus()) {
            case QUEUED, TRIAGE -> {
                List<Ticket> line = queue.order(tickets.findByTeamAndStatusIn(t.getTeam(), EnumSet.of(t.getStatus())));
                int position = Math.max(0, indexOf(line, t.getId()));
                double throughput = tickets.countByTeamAndResolvedAtAfter(t.getTeam(), now.minus(THROUGHPUT_WINDOW))
                        / (double) THROUGHPUT_WINDOW.toHours();
                Instant at = etaAt(now, position, throughput, work);
                yield Optional.of(at == null ? new Eta(null, FALLBACK) : new Eta(at, null));
            }
            case IN_PROGRESS -> Optional.of(new Eta(etaAt(now, 0, 1, work), null));
            case FULFILLING -> Optional.of(new Eta(null, "being set up now"));
            case AWAITING_APPROVAL -> Optional.of(new Eta(null, "after your manager approves"));
            case AWAITING_EMPLOYEE -> Optional.of(new Eta(null, "after you reply"));
            default -> Optional.empty();
        };
    }

    private static int indexOf(List<Ticket> line, Long id) {
        for (int i = 0; i < line.size(); i++) {
            if (line.get(i).getId().equals(id)) {
                return i;
            }
        }
        return -1;
    }
}
