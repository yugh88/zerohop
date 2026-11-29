package io.zerohop.triage.approvals;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.zerohop.triage.common.ApiException;
import io.zerohop.triage.diagnostics.IdentityPort;
import io.zerohop.triage.diagnostics.IdentitySnapshot;
import io.zerohop.triage.events.EventRecorder;
import io.zerohop.triage.people.Directory;
import io.zerohop.triage.people.Person;
import io.zerohop.triage.taxonomy.FieldDef;
import io.zerohop.triage.taxonomy.Intent;
import io.zerohop.triage.taxonomy.Taxonomy;
import io.zerohop.triage.workflow.ApprovalGateway;
import io.zerohop.triage.workflow.AssignmentService;
import io.zerohop.triage.workflow.StateMachine;
import io.zerohop.triage.workflow.Ticket;
import io.zerohop.triage.workflow.TicketRepository;
import io.zerohop.triage.workflow.TicketStatus;
import java.time.Clock;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Privileged requests (docs/08 section 5.4). Everything around the approval is automated (approver lookup, pre-checks,
 * reminders, escalation, provisioning); the approval itself is always a human decision (non-negotiable 1).
 */
@Service
public class ApprovalService implements ApprovalGateway {
    private static final Logger log = LoggerFactory.getLogger(ApprovalService.class);
    static final String PROFILE_FIELD = "vpn_profile";

    private final ApprovalRepository approvals;
    private final TicketRepository tickets;
    private final ProvisioningPort provisioning;
    private final IdentityPort identity;
    private final Directory directory;
    private final EventRecorder events;
    private final AssignmentService assignment;
    private final Taxonomy taxonomy;
    private final ApprovalProperties props;
    private final Clock clock;

    public ApprovalService(ApprovalRepository approvals, TicketRepository tickets, ProvisioningPort provisioning, IdentityPort identity,
                           Directory directory, EventRecorder events, AssignmentService assignment, Taxonomy taxonomy,
                           ApprovalProperties props, Clock clock, MeterRegistry meters) {
        this.approvals = approvals;
        this.tickets = tickets;
        this.provisioning = provisioning;
        this.identity = identity;
        this.directory = directory;
        this.events = events;
        this.assignment = assignment;
        this.taxonomy = taxonomy;
        this.props = props;
        this.clock = clock;
        Gauge.builder("zerohop.approvals.pending", approvals, r -> r.countByStatus(ApprovalStatus.PENDING))
                .description("Approvals waiting for a human decision").register(meters);
    }

    // ------------------------------------------------------------------ request (called from ticket workflow)

    @Override
    @Transactional
    public void request(Ticket t, Person requester) {
        Intent intent = taxonomy.intent(t.getIntent());
        String profile = profile(t, intent);
        String action = intent.approval().action() + ":" + IdentityPort.vpnGroupFor(profile).substring("vpn-".length());
        Optional<Person> manager = directory.managerOf(requester.getId());
        if (manager.isEmpty() || !SodPolicy.eligibleApprover(manager.get().getId(), requester.getId(), t.getAssigneeId())) {
            // Directory has no usable approver: a person on the triage desk assigns one manually (doc 07 section 7).
            moveTo(t, TicketStatus.TRIAGE);
            t.setTeam(taxonomy.routing().triageTeam());
            t.setAssigneeId(null);
            events.record(t, EventRecorder.SYSTEM, "approver_missing", Map.of("action", action));
            return;
        }
        IdentitySnapshot id = identity.lookup(requester.getId());
        Map<String, Object> checks = new LinkedHashMap<>();
        checks.put("activeEmployee", id.active());
        checks.put("managerFound", true);
        checks.put("alreadyMember", id.vpnGroups().contains(IdentityPort.vpnGroupFor(profile)));
        checks.put("profileAllowed", profileAllowed(profile, requester));
        if (Boolean.TRUE.equals(checks.get("alreadyMember"))) {
            moveTo(t, TicketStatus.RESOLVED);
            t.setResolvedAt(clock.instant());
            t.setOutcome("already_entitled");
            events.record(t, EventRecorder.SYSTEM, "resolved", Map.of("outcome", "already_entitled", "action", action,
                    "resolution", "You already have this access - restart the VPN client"));
            return;
        }
        Approval a = approvals.save(new Approval(t.getId(), manager.get().getId(), action, clock.instant(), checks));
        t.setTeam(intent.team());
        moveTo(t, TicketStatus.AWAITING_APPROVAL);
        events.record(t, EventRecorder.SYSTEM, "approval_requested", Map.of("approvalId", a.getId(), "approverId", a.getApproverId(),
                "approverName", manager.get().getName(), "action", action, "checks", checks));
    }

    @Override
    @Transactional
    public void cancel(Ticket t, Person actor) {
        approvals.findFirstByTicketIdAndStatus(t.getId(), ApprovalStatus.PENDING).ifPresent(a -> {
            a.decide(ApprovalStatus.CANCELLED, "Request cancelled by the employee", clock.instant());
            events.record(t, actor.getId(), "approval_cancelled", Map.of("approvalId", a.getId()));
        });
    }

    // ------------------------------------------------------------------ decide (the human step)

    @Transactional
    public ApprovalView decide(long approvalId, DecisionRequest req, Person actor) {
        Approval a = approvals.findById(approvalId).orElseThrow(() -> ApiException.notFound("Approval " + approvalId));
        Ticket t = tickets.findById(a.getTicketId()).orElseThrow(() -> ApiException.notFound("Ticket " + a.getTicketId()));
        List<String> sod = SodPolicy.violations(actor.getId(), a.getApproverId(), t.getRequesterId(), t.getAssigneeId());
        if (!sod.isEmpty()) {
            log.warn("SoD blocked approval {} by {}: {}", a.getId(), actor.getId(), sod);
            throw ApiException.forbidden(String.join("; ", sod));
        }
        if (!a.isPending()) {
            throw ApiException.conflict("This request was already " + a.getStatus().db());
        }
        String reason = req.reason() == null || req.reason().isBlank() ? null : req.reason().trim();
        Instant now = clock.instant();
        if ("deny".equals(req.decision())) {
            if (reason == null) {
                throw ApiException.invalidFields(Map.of("reason", "Say why, so the employee knows what to do next"));
            }
            a.decide(ApprovalStatus.DENIED, reason, now);
            events.record(t, actor.getId(), "approval_decided", Map.of("approvalId", a.getId(), "decision", "deny", "reason", reason));
            StateMachine.transition(t, TicketStatus.RESOLVED);
            t.setResolvedAt(now);
            t.setOutcome("access_denied");
            events.record(t, EventRecorder.SYSTEM, "resolved", Map.of("outcome", "access_denied", "resolution", reason));
        } else {
            a.decide(ApprovalStatus.APPROVED, reason, now);
            approvals.saveAndFlush(a);
            Map<String, Object> data = new LinkedHashMap<>(Map.of("approvalId", a.getId(), "decision", "approve"));
            if (reason != null) {
                data.put("reason", reason);
            }
            events.record(t, actor.getId(), "approval_decided", data);
            StateMachine.transition(t, TicketStatus.FULFILLING);
            fulfil(t, a);
        }
        t.touch(now);
        tickets.saveAndFlush(t);
        return view(a, t);
    }

    /** Automated execution of an approved change. Failure sends the ticket to IAM; the approval stays valid. */
    private void fulfil(Ticket t, Approval a) {
        if (a.getStatus() != ApprovalStatus.APPROVED || !Objects.equals(a.getTicketId(), t.getId())) {
            throw new ProvisioningRefusedException("Provisioning requires an approved approval for this ticket");
        }
        try {
            ProvisioningPort.Grant g = provisioning.grant(t.getId(), a.getAction(), "approval-" + a.getId());
            events.record(t, EventRecorder.SYSTEM, "provisioned", Map.of("action", a.getAction(), "reference", g.reference(),
                    "idempotencyKey", g.idempotencyKey()));
            StateMachine.transition(t, TicketStatus.RESOLVED);
            t.setResolvedAt(clock.instant());
            t.setOutcome("access_granted");
            events.record(t, EventRecorder.SYSTEM, "resolved", Map.of("outcome", "access_granted",
                    "resolution", "Access granted - restart the VPN client"));
        } catch (ProvisioningRefusedException e) {
            throw e;
        } catch (RuntimeException e) {
            log.warn("Provisioning failed for ticket {}: {}", t.getId(), e.getMessage());
            StateMachine.transition(t, TicketStatus.QUEUED);
            t.setTeam(taxonomy.routing().provisioningFallbackTeam());
            t.setAssigneeId(null);
            assignment.assign(t);
            events.record(t, EventRecorder.SYSTEM, "provisioning_failed", Map.of("action", a.getAction(), "error",
                    String.valueOf(e.getMessage())));
        }
    }

    // ------------------------------------------------------------------ inbox

    @Transactional(readOnly = true)
    public List<ApprovalView> inbox(Person approver, String status) {
        List<Approval> list = status == null || status.isBlank() || status.equals("pending")
                ? approvals.findByApproverIdAndStatusOrderByRequestedAtAsc(approver.getId(), ApprovalStatus.PENDING)
                : approvals.findByApproverIdOrderByRequestedAtDesc(approver.getId());
        return list.stream().map(a -> view(a, tickets.findById(a.getTicketId()).orElseThrow())).toList();
    }

    @Transactional(readOnly = true)
    public long pendingCount(Person approver) {
        return approvals.countByApproverIdAndStatus(approver.getId(), ApprovalStatus.PENDING);
    }

    ApprovalView viewOf(Approval a) {
        return view(a, tickets.findById(a.getTicketId()).orElseThrow());
    }

    ApprovalView view(Approval a, Ticket t) {
        Person requester = directory.find(t.getRequesterId()).orElse(null);
        Map<String, Object> f = t.getFields();
        return new ApprovalView(a.getId(), t.getId(), t.getRef(),
                requester == null ? new ApprovalView.Person(t.getRequesterId(), t.getRequesterId(), null)
                        : new ApprovalView.Person(requester.getId(), requester.getName(), requester.getTitle()),
                a.getAction(), str(f.get(PROFILE_FIELD)), str(f.get("business_reason")), str(f.get("needed_until")), t.getText(),
                a.getChecks(), a.getEscalationLevel() > 0 ? "escalation" : a.getDelegatedAt() != null ? "delegate" : "manager", a.getStatus().db(), a.getRequestedAt(),
                a.getRemindedAt(), a.getDecidedAt(), a.getReason(), a.getEscalationLevel(), t.getStatus().db());
    }

    // ------------------------------------------------------------------ helpers

    private static String profile(Ticket t, Intent intent) {
        Object chosen = t.getFields().get(PROFILE_FIELD);
        if (chosen != null) {
            return chosen.toString();
        }
        return intent.fields().stream().filter(f -> f.key().equals(PROFILE_FIELD)).findFirst().map(FieldDef::options)
                .filter(o -> !o.isEmpty()).map(o -> o.get(0)).orElse(null);
    }

    boolean profileAllowed(String profile, Person requester) {
        return props.restrictedProfiles().stream().filter(r -> r.profile().equals(profile)).findFirst()
                .map(r -> requester.getTitle() != null && requester.getTitle().matches(".*(" + r.titlePattern() + ").*"))
                .orElse(true);
    }

    private static void moveTo(Ticket t, TicketStatus to) {
        if (t.getStatus() != to) {
            StateMachine.transition(t, to);
        }
    }

    private static String str(Object o) {
        return o == null ? null : o.toString();
    }
}
