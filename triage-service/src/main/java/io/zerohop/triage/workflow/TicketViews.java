package io.zerohop.triage.workflow;

import io.zerohop.triage.approvals.Approval;
import io.zerohop.triage.approvals.ApprovalRepository;
import io.zerohop.triage.people.Directory;
import io.zerohop.triage.people.Person;
import io.zerohop.triage.routing.Arm;
import io.zerohop.triage.taxonomy.Category;
import io.zerohop.triage.taxonomy.Intent;
import io.zerohop.triage.taxonomy.Taxonomy;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.springframework.stereotype.Component;

/** Builds {@link TicketView}s: names, labels, timeline and the viewer's allowed actions. */
@Component
public class TicketViews {
    private final TicketEventRepository events;
    private final ApprovalRepository approvals;
    private final Directory directory;
    private final Taxonomy taxonomy;
    private final TicketPermissions permissions;
    private final QueueService queue;
    private final EtaService eta;

    public TicketViews(TicketEventRepository events, ApprovalRepository approvals, Directory directory, Taxonomy taxonomy,
                       TicketPermissions permissions, QueueService queue, EtaService eta) {
        this.events = events;
        this.approvals = approvals;
        this.directory = directory;
        this.taxonomy = taxonomy;
        this.permissions = permissions;
        this.queue = queue;
        this.eta = eta;
    }

    /** Full view with timeline (detail screens). */
    public TicketView view(Ticket t, Person viewer) {
        Map<String, String> names = new HashMap<>();
        List<TicketView.TimelineEntry> timeline = events.findByTicketIdOrderByAtAscIdAsc(t.getId()).stream()
                .map(e -> new TicketView.TimelineEntry(e.getId(), e.getAt(), e.getActorId(),
                        names.computeIfAbsent(e.getActorId(), directory::nameOf), e.getType(), e.getData()))
                .toList();
        TicketView.ApprovalSummary approval = approvals.findByTicketIdOrderByIdDesc(t.getId()).stream().findFirst()
                .map(this::approval).orElse(null);
        return build(t, viewer, timeline, approval);
    }

    /** Row view without timeline (single ticket). */
    public TicketView row(Ticket t, Person viewer) {
        return rows(List.of(t), viewer).get(0);
    }

    /** Row views for a page: people and learned work estimates are loaded once for the whole page (no N+1). */
    public List<TicketView> rows(List<Ticket> page, Person viewer) {
        java.util.Set<String> ids = new java.util.HashSet<>();
        page.forEach(t -> {
            ids.add(t.getRequesterId());
            if (t.getAssigneeId() != null) {
                ids.add(t.getAssigneeId());
            }
        });
        Map<String, TicketView.PersonRef> people = new HashMap<>();
        directory.findAll(ids).forEach(p -> people.put(p.getId(), new TicketView.PersonRef(p.getId(), p.getName(), p.getTitle())));
        java.util.function.Function<String, TicketView.PersonRef> lookup = id -> people.getOrDefault(id, new TicketView.PersonRef(id, id, null));
        java.util.function.Function<String, Double> work = queue.expectedWorkLookup();
        return page.stream().map(t -> build(t, viewer, List.of(), null, lookup, work)).toList();
    }

    private TicketView build(Ticket t, Person viewer, List<TicketView.TimelineEntry> timeline, TicketView.ApprovalSummary approval) {
        return build(t, viewer, timeline, approval, this::person, i -> queue.expectedWorkH(i));
    }

    private TicketView build(Ticket t, Person viewer, List<TicketView.TimelineEntry> timeline, TicketView.ApprovalSummary approval,
                             java.util.function.Function<String, TicketView.PersonRef> person, java.util.function.Function<String, Double> work) {
        Intent intent = taxonomy.findIntent(t.getIntent()).orElse(null);
        java.util.Optional<EtaService.Eta> eta = etaFor(t, viewer); // computed once per view
        // Shadow predictions on legacy tickets stay server-side: showing them would leak treatment into the control arm.
        boolean showPrediction = t.getArm() == Arm.TREATMENT && !"legacy".equals(t.getRoutingDecision());
        return new TicketView(t.getId(), t.getRef(), t.getText(), t.getSelectedCategory(), categoryLabel(t.getSelectedCategory()),
                t.getIntent(), intent == null ? null : intent.label(), t.getCategory(), categoryLabel(t.getCategory()),
                new TicketView.TeamRef(t.getTeam(), taxonomy.hasTeam(t.getTeam()) ? taxonomy.team(t.getTeam()).label() : t.getTeam()),
                t.getStatus(), t.getArm(), t.isPilot(), t.isPrivileged(), t.getRoutingDecision(),
                showPrediction ? t.getPrediction() : Map.of(), t.getFields(), t.getDiagnostics(),
                person.apply(t.getRequesterId()), t.getAssigneeId() == null ? null : person.apply(t.getAssigneeId()),
                t.getPriority(), t.getRerouteCount(), t.getReopenCount(), t.getDuplicateCount(), t.getOutcome(), t.getCsat(),
                t.getCreatedAt(), t.getUpdatedAt(), t.getFirstAssignedAt(), t.getResolvedAt(), t.getClosedAt(), t.getSlaDueAt(),
                t.getVersion(), permissions.allowedActions(t, viewer), timeline, approval,
                t.getIntent() == null ? null : work.apply(t.getIntent()),
                eta.map(EtaService.Eta::at).orElse(null), eta.map(EtaService.Eta::text).orElse(null));
    }

    /** ETA is for the employee who raised the ticket (agents see SLA chips instead). */
    private java.util.Optional<EtaService.Eta> etaFor(Ticket t, Person viewer) {
        return t.getRequesterId().equals(viewer.getId()) && t.isOpen() ? eta.eta(t) : java.util.Optional.empty();
    }

    private TicketView.ApprovalSummary approval(Approval a) {
        return new TicketView.ApprovalSummary(a.getId(), a.getStatus().db(), person(a.getApproverId()), a.getAction(), a.getRequestedAt(),
                a.getDecidedAt(), a.getReason(), a.getEscalationLevel(), a.getChecks());
    }

    private TicketView.PersonRef person(String id) {
        return directory.find(id).map(p -> new TicketView.PersonRef(p.getId(), p.getName(), p.getTitle()))
                .orElse(new TicketView.PersonRef(id, id, null));
    }

    private String categoryLabel(String key) {
        return taxonomy.findCategory(key).map(Category::label).orElse(key);
    }
}
