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
        return list(viewer, scope, status, q, page, size, null);
    }

    /** {@code after} = keyset cursor "createdAtMillis_id" from a previous page's {@code next} (time-ordered scopes only). */
    @Transactional(readOnly = true)
    public PageView<TicketView> list(Person viewer, String scope, String status, String q, int page, int size, String after) {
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
                    throw ApiException.forbidden("Team queues are for support analysts in resolver teams");
                }
                specs.add((root, query, cb) -> cb.equal(root.get("team"), viewer.getTeam()));
                if (status == null) {
                    specs.add((root, query, cb) -> root.get("status").in(TicketStatus.OPEN));
                }
                sort = Sort.by(Sort.Order.asc("priority"), Sort.Order.asc("createdAt"));
            }
            case "triage" -> {
                if (!viewer.isAgentOf(taxonomy.routing().triageTeam())) {
                    throw ApiException.forbidden("The triage queue is for Service Desk support analysts");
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
        int pageSize = Math.max(1, Math.min(size, MAX_SIZE));
        if (after != null && !after.isBlank() && !"team".equals(s) && !"triage".equals(s)) {
            String[] parts = after.split("_", 2);
            java.time.Instant at;
            long afterId;
            try {
                at = java.time.Instant.ofEpochMilli(Long.parseLong(parts[0]));
                afterId = Long.parseLong(parts[1]);
            } catch (RuntimeException e) {
                throw ApiException.badRequest("Invalid cursor");
            }
            specs.add((root, query, cb) -> cb.or(cb.lessThan(root.get("createdAt"), at),
                    cb.and(cb.equal(root.get("createdAt"), at), cb.lessThan(root.get("id"), afterId))));
            Specification<Ticket> keyset = (root, query, cb) -> cb.and(specs.stream()
                    .map(x -> x.toPredicate(root, query, cb)).toArray(Predicate[]::new));
            List<Ticket> rows = tickets.findBy(keyset, f -> f.sortBy(Sort.by(Sort.Order.desc("createdAt"), Sort.Order.desc("id")))
                    .limit(pageSize + 1).all());
            return keysetPage(rows, pageSize, viewer);
        }
        Specification<Ticket> spec = (root, query, cb) -> cb.and(specs.stream()
                .map(x -> x.toPredicate(root, query, cb)).toArray(Predicate[]::new));
        if ("team".equals(s)) {
            // Team queues (open tickets of one team, hundreds at most) are ordered by the dispatch policy in memory.
            List<Ticket> ordered = queue.order(tickets.findAll(spec));
            int from = Math.min(Math.max(page, 0) * pageSize, ordered.size());
            List<TicketView> items = views.rows(ordered.subList(from, Math.min(from + pageSize, ordered.size())), viewer);
            return new PageView<>(items, Math.max(page, 0), pageSize, ordered.size());
        }
        Page<Ticket> result = tickets.findAll(spec, PageRequest.of(Math.max(page, 0), pageSize, sort.and(Sort.by("id"))));
        String next = null;
        if (!"team".equals(s) && !"triage".equals(s) && result.hasNext() && !result.getContent().isEmpty()) {
            Ticket last = result.getContent().get(result.getContent().size() - 1);
            next = last.getCreatedAt().toEpochMilli() + "_" + last.getId();
        }
        return new PageView<>(views.rows(result.getContent(), viewer), result.getNumber(), pageSize, result.getTotalElements(), next);
    }

    private PageView<TicketView> keysetPage(List<Ticket> rows, int pageSize, Person viewer) {
        boolean more = rows.size() > pageSize;
        List<Ticket> page = more ? rows.subList(0, pageSize) : rows;
        String next = more ? page.get(page.size() - 1).getCreatedAt().toEpochMilli() + "_" + page.get(page.size() - 1).getId() : null;
        return new PageView<>(views.rows(page, viewer), 0, pageSize, -1, next);
    }
}
