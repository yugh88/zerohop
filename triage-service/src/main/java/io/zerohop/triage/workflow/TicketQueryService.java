package io.zerohop.triage.workflow;

import io.zerohop.triage.common.ApiException;
import io.zerohop.triage.people.Person;
import io.zerohop.triage.taxonomy.Taxonomy;
import jakarta.persistence.criteria.Predicate;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Paged, role-filtered ticket lists. scope=mine: tickets I raised or that are assigned to me; team: my team's queue
 * (agents); triage: the triage queue (triage-team agents); all: everything (admin).
 */
@Service
public class TicketQueryService {
    static final int MAX_SIZE = 100;
    private static final Pattern REF = Pattern.compile("(?i)^ZH-(\\d+)$");

    private final TicketRepository tickets;
    private final TicketViews views;
    private final Taxonomy taxonomy;
    private final QueueService queue;

    public TicketQueryService(TicketRepository tickets, TicketViews views, Taxonomy taxonomy, QueueService queue) {
        this.tickets = tickets;
        this.views = views;
        this.taxonomy = taxonomy;
        this.queue = queue;
    }

    @Transactional(readOnly = true)
    public PageView<TicketView> list(Person viewer, String scope, String status, String q, int page, int size) {
        String s = scope == null ? "mine" : scope;
        List<Specification<Ticket>> specs = new ArrayList<>();
        Sort sort;
        switch (s) {
            case "mine" -> {
                specs.add((root, query, cb) -> cb.or(cb.equal(root.get("requesterId"), viewer.getId()),
                        cb.equal(root.get("assigneeId"), viewer.getId())));
                sort = Sort.by(Sort.Order.desc("createdAt"));
            }
            case "team" -> {
                if (!viewer.hasRole(Person.AGENT) || viewer.getTeam() == null) {
                    throw ApiException.forbidden("Team queues are for resolver agents");
                }
                specs.add((root, query, cb) -> cb.equal(root.get("team"), viewer.getTeam()));
                if (status == null) {
                    specs.add((root, query, cb) -> root.get("status").in(TicketStatus.OPEN));
                }
                sort = Sort.by(Sort.Order.asc("priority"), Sort.Order.asc("createdAt"));
            }
            case "triage" -> {
                if (!viewer.isAgentOf(taxonomy.routing().triageTeam())) {
                    throw ApiException.forbidden("The triage queue is for Service Desk triage agents");
                }
                specs.add((root, query, cb) -> cb.equal(root.get("status"), TicketStatus.TRIAGE));
                sort = Sort.by(Sort.Order.asc("priority"), Sort.Order.asc("createdAt"));
            }
            case "all" -> {
                if (!viewer.hasRole(Person.ADMIN)) {
                    throw ApiException.forbidden("Only admins can list all tickets");
                }
                sort = Sort.by(Sort.Order.desc("createdAt"));
            }
            default -> throw ApiException.badRequest("scope must be mine, team, triage or all");
        }
        if (status != null && !status.isBlank()) {
            List<TicketStatus> statuses = new ArrayList<>();
            for (String part : status.split(",")) {
                try {
                    statuses.add(TicketStatus.fromDb(part.trim()));
                } catch (IllegalArgumentException e) {
                    throw ApiException.badRequest("Unknown status " + part);
                }
            }
            specs.add((root, query, cb) -> root.get("status").in(statuses));
        }
        if (q != null && !q.isBlank()) {
            Matcher ref = REF.matcher(q.trim());
            if (ref.matches()) {
                long id = Long.parseLong(ref.group(1)) - 10000;
                specs.add((root, query, cb) -> cb.equal(root.get("id"), id));
            } else {
                String like = "%" + q.trim().toLowerCase(Locale.ROOT).replace("%", "\\%").replace("_", "\\_") + "%";
                specs.add((root, query, cb) -> cb.like(cb.lower(root.get("text")), like, '\\'));
            }
        }
        Specification<Ticket> spec = (root, query, cb) -> cb.and(specs.stream()
                .map(x -> x.toPredicate(root, query, cb)).toArray(Predicate[]::new));
        int pageSize = Math.max(1, Math.min(size, MAX_SIZE));
        if ("team".equals(s)) {
            // Team queues (open tickets of one team, hundreds at most) are ordered by the dispatch policy in memory.
            List<Ticket> ordered = queue.order(tickets.findAll(spec));
            int from = Math.min(Math.max(page, 0) * pageSize, ordered.size());
            List<TicketView> items = ordered.subList(from, Math.min(from + pageSize, ordered.size())).stream()
                    .map(t -> views.row(t, viewer)).toList();
            return new PageView<>(items, Math.max(page, 0), pageSize, ordered.size());
        }
        Page<Ticket> result = tickets.findAll(spec, PageRequest.of(Math.max(page, 0), pageSize, sort.and(Sort.by("id"))));
        return new PageView<>(result.getContent().stream().map(t -> views.row(t, viewer)).toList(), result.getNumber(), pageSize,
                result.getTotalElements());
    }
}
