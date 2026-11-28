package io.zerohop.triage.approvals;

import io.zerohop.triage.events.EventRecorder;
import io.zerohop.triage.people.Directory;
import io.zerohop.triage.people.Person;
import io.zerohop.triage.workflow.Ticket;
import io.zerohop.triage.workflow.TicketRepository;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Map;
import java.util.Optional;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Reminder after 4 h, hand-over to the approver's named delegate after 12 h, escalation to the manager's manager after 24 h. Runs every 15 minutes on every replica;
 * the conditional updates make each step happen exactly once.
 */
@Component
public class ApprovalTimers {
    public record Result(int reminded, int escalated, int delegated) {
        public Result(int reminded, int escalated) {
            this(reminded, escalated, 0);
        }
    }

    private final ApprovalRepository approvals;
    private final TicketRepository tickets;
    private final Directory directory;
    private final EventRecorder events;
    private final Clock clock;
    private final Duration remindAfter;
    private final Duration delegateAfter;
    private final Duration escalateAfter;

    public ApprovalTimers(ApprovalRepository approvals, TicketRepository tickets, Directory directory, EventRecorder events, Clock clock,
                          @Value("${zerohop.workflow.approval-reminder}") Duration remindAfter,
                          @Value("${zerohop.workflow.approval-delegate:PT12H}") Duration delegateAfter,
                          @Value("${zerohop.workflow.approval-escalate}") Duration escalateAfter) {
        this.approvals = approvals;
        this.tickets = tickets;
        this.directory = directory;
        this.events = events;
        this.clock = clock;
        this.remindAfter = remindAfter;
        this.delegateAfter = delegateAfter;
        this.escalateAfter = escalateAfter;
    }

    @Scheduled(cron = "${zerohop.workflow.approval-timer-cron:0 */15 * * * *}")
    public void scheduled() {
        runOnce();
    }

    @Transactional
    public Result runOnce() {
        Instant now = clock.instant();
        int reminded = 0;
        int escalated = 0;
        int delegated = 0;
        for (Approval a : approvals.findByStatus(ApprovalStatus.PENDING)) {
            Ticket t = tickets.findById(a.getTicketId()).orElse(null);
            if (t == null) {
                continue;
            }
            if (a.getEscalationLevel() == 0 && !a.getRequestedAt().plus(escalateAfter).isAfter(now)) {
                // Escalate to the manager's manager (the original approver's manager, also after a delegation).
                String original = directory.managerOf(t.getRequesterId()).map(Person::getId).orElse(a.getApproverId());
                Optional<Person> next = directory.managerOf(original)
                        .filter(m -> SodPolicy.eligibleApprover(m.getId(), t.getRequesterId(), t.getAssigneeId()));
                if (next.isPresent() && approvals.escalate(a.getId(), next.get().getId(), 0, ApprovalStatus.PENDING) == 1) {
                    events.record(t, EventRecorder.SYSTEM, "approval_escalated", Map.of("approvalId", a.getId(), "from", a.getApproverId(),
                            "to", next.get().getId(), "toName", next.get().getName()));
                    escalated++;
                }
                continue;
            }
            if (a.getDelegatedAt() == null && a.getEscalationLevel() == 0 && !a.getRequestedAt().plus(delegateAfter).isAfter(now)) {
                Optional<Person> delegate = directory.delegateOf(a.getApproverId())
                        .filter(d -> SodPolicy.eligibleApprover(d.getId(), t.getRequesterId(), t.getAssigneeId()));
                if (delegate.isPresent() && approvals.delegate(a.getId(), delegate.get().getId(), now, ApprovalStatus.PENDING) == 1) {
                    events.record(t, EventRecorder.SYSTEM, "approval_delegated", Map.of("approvalId", a.getId(), "from", a.getApproverId(),
                            "to", delegate.get().getId(), "toName", delegate.get().getName()));
                    delegated++;
                    continue;
                }
            }
            if (a.getRemindedAt() == null && !a.getRequestedAt().plus(remindAfter).isAfter(now)
                    && approvals.markReminded(a.getId(), now, ApprovalStatus.PENDING) == 1) {
                events.record(t, EventRecorder.SYSTEM, "approval_reminded", Map.of("approvalId", a.getId(), "approverId", a.getApproverId()));
                reminded++;
            }
        }
        return new Result(reminded, escalated, delegated);
    }
}
