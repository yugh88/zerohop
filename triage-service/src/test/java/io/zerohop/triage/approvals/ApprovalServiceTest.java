package io.zerohop.triage.approvals;

import static io.zerohop.triage.support.TestData.ANANYA;
import static io.zerohop.triage.support.TestData.ERIK;
import static io.zerohop.triage.support.TestData.KARIN;
import static io.zerohop.triage.support.TestData.NO_MANAGER;
import static io.zerohop.triage.support.TestData.SOFIA;
import static io.zerohop.triage.support.TestData.TESSA;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.zerohop.triage.common.ApiException;
import io.zerohop.triage.support.Fixtures;
import io.zerohop.triage.support.ServiceTestBase;
import io.zerohop.triage.workflow.AutoCloseJob;
import io.zerohop.triage.workflow.CreateTicketRequest;
import io.zerohop.triage.workflow.TicketService;
import io.zerohop.triage.workflow.TicketStatus;
import io.zerohop.triage.workflow.TicketView;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpStatus;
import org.springframework.transaction.support.TransactionTemplate;

/** docs/08 section 10: SoD, provisioning once, provisioning failure, deny reason, reminder, escalation, already-member. */
class ApprovalServiceTest extends ServiceTestBase {
    @Autowired
    ApprovalService approvals;
    @Autowired
    ApprovalRepository repo;
    @Autowired
    TicketService tickets;
    @Autowired
    SimulatedProvisioningAdapter provisioning;
    @Autowired
    ApprovalTimers timers;
    @Autowired
    AutoCloseJob autoClose;
    @Autowired
    TransactionTemplate tx;

    static final DecisionRequest APPROVE = new DecisionRequest("approve", null);

    @BeforeEach
    void cleanProvisioning() {
        provisioning.reset();
    }

    TicketView requestAccess(String who, String profile) {
        classifyAs(Fixtures.vpnNewAccess());
        return tickets.create(person(who), new CreateTicketRequest("I need VPN access for the lab", null, null,
                Map.of("vpn_profile", profile, "business_reason", "Lab testing"), null), null).ticket();
    }

    long approvalOf(TicketView t) {
        return t.approval().id();
    }

    static HttpStatus status(Throwable e) {
        return ((ApiException) e).status();
    }

    @Test
    void requestGoesToTheLineManagerWithPreChecks() {
        TicketView t = requestAccess(ANANYA, "Engineering lab");
        assertThat(t.status()).isEqualTo(TicketStatus.AWAITING_APPROVAL);
        Approval a = repo.findById(approvalOf(t)).orElseThrow();
        assertThat(a.getApproverId()).isEqualTo(ERIK);
        assertThat(a.getAction()).isEqualTo("vpn.grant:engineering-lab");
        assertThat(a.getChecks()).containsEntry("activeEmployee", true).containsEntry("managerFound", true)
                .containsEntry("alreadyMember", false).containsEntry("profileAllowed", true);
        assertThat(approvals.inbox(person(ERIK), "pending")).singleElement().satisfies(v -> {
            assertThat(v.requester().name()).isEqualTo("Ananya Iyer");
            assertThat(v.profile()).isEqualTo("Engineering lab");
            assertThat(v.businessReason()).isEqualTo("Lab testing");
            assertThat(v.approverRelation()).isEqualTo("manager");
        });
        assertThat(approvals.pendingCount(person(ERIK))).isEqualTo(1);
    }

    @Test
    void restrictedProfileIsFlaggedInPreChecks() {
        TicketView t = requestAccess(ANANYA, "Partner / contractor");
        assertThat(repo.findById(approvalOf(t)).orElseThrow().getChecks()).containsEntry("profileAllowed", false);
    }

    @Test
    void approveProvisionsExactlyOnceAndResolves() {
        TicketView t = requestAccess(ANANYA, "Corporate (standard)");
        ApprovalView v = approvals.decide(approvalOf(t), APPROVE, person(ERIK));
        assertThat(v.status()).isEqualTo("approved");
        assertThat(v.ticketStatus()).isEqualTo("resolved");
        assertThat(provisioning.executed()).singleElement().satisfies(g -> {
            assertThat(g.ticketId()).isEqualTo(t.id());
            assertThat(g.action()).isEqualTo("vpn.grant:corporate");
            assertThat(g.idempotencyKey()).isEqualTo("approval-" + approvalOf(t));
        });
        TicketView after = tickets.get(t.id(), person(ANANYA));
        assertThat(after.status()).isEqualTo(TicketStatus.RESOLVED);
        assertThat(after.outcome()).isEqualTo("access_granted");
        assertThat(after.timeline()).extracting("type").containsSubsequence("approval_requested", "approval_decided", "provisioned", "resolved");
        // A retried grant with the same idempotency key is not executed twice.
        tx.executeWithoutResult(s -> provisioning.grant(t.id(), "vpn.grant:corporate", "approval-" + approvalOf(t)));
        assertThat(provisioning.executed()).hasSize(1);
        // Deciding again is a conflict, not a second grant.
        assertThatThrownBy(() -> approvals.decide(approvalOf(t), APPROVE, person(ERIK)))
                .satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.CONFLICT));
        assertThat(provisioning.executed()).hasSize(1);
    }

    @Test
    void provisioningRefusesWithoutAnApprovedApproval() {
        TicketView t = requestAccess(ANANYA, "Corporate (standard)");
        assertThatThrownBy(() -> tx.executeWithoutResult(s -> provisioning.grant(t.id(), "vpn.grant:corporate", "sneaky")))
                .isInstanceOf(ProvisioningRefusedException.class);
        assertThatThrownBy(() -> provisioning.grant(t.id(), "vpn.grant:corporate", "no-tx")).isInstanceOf(RuntimeException.class);
        assertThat(provisioning.executed()).isEmpty();
    }

    @Test
    void approvalForOneActionDoesNotAuthoriseAnother() {
        TicketView t = requestAccess(ANANYA, "Corporate (standard)");
        approvals.decide(approvalOf(t), APPROVE, person(ERIK));
        assertThatThrownBy(() -> tx.executeWithoutResult(s -> provisioning.grant(t.id(), "vpn.grant:engineering-lab", "other")))
                .isInstanceOf(ProvisioningRefusedException.class);
    }

    @Test
    void provisioningFailureSendsTheTicketToIamAndKeepsTheApproval() {
        TicketView t = requestAccess(ANANYA, "Corporate (standard)");
        provisioning.failNextGrant();
        ApprovalView v = approvals.decide(approvalOf(t), APPROVE, person(ERIK));
        assertThat(v.status()).isEqualTo("approved");
        TicketView after = tickets.get(t.id(), person(ANANYA));
        assertThat(after.status()).isEqualTo(TicketStatus.QUEUED);
        assertThat(after.team().key()).isEqualTo("iam_access");
        assertThat(after.assignee().id()).isEqualTo(SOFIA);
        assertThat(after.timeline()).extracting("type").contains("provisioning_failed");
        assertThat(provisioning.executed()).isEmpty();
    }

    @Test
    void onlyTheAssignedApproverMayDecide() {
        TicketView t = requestAccess(ANANYA, "Corporate (standard)");
        assertThatThrownBy(() -> approvals.decide(approvalOf(t), APPROVE, person(KARIN)))
                .satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.FORBIDDEN));
        assertThatThrownBy(() -> approvals.decide(approvalOf(t), APPROVE, person(ANANYA)))
                .satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.FORBIDDEN));
        assertThat(provisioning.executed()).isEmpty();
    }

    @Test
    void approverWhoIsAlsoRequesterOrAssigneeIsBlocked() {
        TicketView t = requestAccess(ANANYA, "Corporate (standard)");
        long id = approvalOf(t);
        // Tamper: make the approval point at the requester, then at the assignee.
        jdbc.update("update approvals set approver_id = ? where id = ?", ANANYA, id);
        assertThatThrownBy(() -> approvals.decide(id, APPROVE, person(ANANYA)))
                .satisfies(e -> assertThat(e).hasMessageContaining("your own request"));
        jdbc.update("update approvals set approver_id = ? where id = ?", ERIK, id);
        jdbc.update("update tickets set assignee_id = ? where id = ?", ERIK, t.id());
        assertThatThrownBy(() -> approvals.decide(id, APPROVE, person(ERIK)))
                .satisfies(e -> assertThat(e).hasMessageContaining("support analyst working the ticket"));
        assertThat(provisioning.executed()).isEmpty();
    }

    @Test
    void denyRequiresAReasonAndResolvesWithIt() {
        TicketView t = requestAccess(ANANYA, "Corporate (standard)");
        assertThatThrownBy(() -> approvals.decide(approvalOf(t), new DecisionRequest("deny", " "), person(ERIK)))
                .satisfies(e -> assertThat(((ApiException) e).fieldErrors()).containsKey("reason"));
        ApprovalView v = approvals.decide(approvalOf(t), new DecisionRequest("deny", "Use the partner portal instead"), person(ERIK));
        assertThat(v.status()).isEqualTo("denied");
        assertThat(v.reason()).isEqualTo("Use the partner portal instead");
        TicketView after = tickets.get(t.id(), person(ANANYA));
        assertThat(after.status()).isEqualTo(TicketStatus.RESOLVED);
        assertThat(after.outcome()).isEqualTo("access_denied");
        assertThat(provisioning.executed()).isEmpty();
    }

    @Test
    void reminderAtFourHoursAndEscalationAtTwentyFourHours() {
        TicketView t = requestAccess(ANANYA, "Corporate (standard)");
        long id = approvalOf(t);
        clock.advance(Duration.ofHours(3).plusMinutes(59));
        assertThat(timers.runOnce()).isEqualTo(new ApprovalTimers.Result(0, 0));
        clock.advance(Duration.ofMinutes(1)); // v1.1: reminder at 4 h
        assertThat(timers.runOnce()).isEqualTo(new ApprovalTimers.Result(1, 0));
        assertThat(timers.runOnce()).isEqualTo(new ApprovalTimers.Result(0, 0)); // idempotent
        assertThat(repo.findById(id).orElseThrow().getRemindedAt()).isNotNull();

        clock.advance(Duration.ofHours(8)); // 12 h: Erik has no named delegate, so nothing changes
        assertThat(timers.runOnce()).isEqualTo(new ApprovalTimers.Result(0, 0));
        clock.advance(Duration.ofHours(12));
        assertThat(timers.runOnce()).isEqualTo(new ApprovalTimers.Result(0, 1));
        assertThat(timers.runOnce()).isEqualTo(new ApprovalTimers.Result(0, 0));
        Approval a = repo.findById(id).orElseThrow();
        assertThat(a.getApproverId()).isEqualTo(KARIN);
        assertThat(a.getEscalationLevel()).isEqualTo(1);
        assertThat(approvals.inbox(person(ERIK), "pending")).isEmpty();
        assertThat(approvals.inbox(person(KARIN), "pending")).singleElement()
                .satisfies(v -> assertThat(v.approverRelation()).isEqualTo("escalation"));
        // After escalation only Karin may decide.
        assertThatThrownBy(() -> approvals.decide(id, APPROVE, person(ERIK)))
                .satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.FORBIDDEN));
        approvals.decide(id, APPROVE, person(KARIN));
        assertThat(tickets.get(t.id(), person(ANANYA)).timeline()).extracting("type")
                .containsSubsequence("approval_reminded", "approval_escalated", "approval_decided", "provisioned");
    }

    @Test
    void alreadyAMemberShortCircuitsWithoutAnApproval() {
        // Tessa already has the corporate VPN group in the simulated directory.
        TicketView t = requestAccess(TESSA, "Corporate (standard)");
        assertThat(t.status()).isEqualTo(TicketStatus.RESOLVED);
        assertThat(t.outcome()).isEqualTo("already_entitled");
        assertThat(t.approval()).isNull();
        assertThat(repo.count()).isZero();
    }

    @Test
    void noManagerSendsTheRequestToTriageForManualApproverAssignment() {
        TicketView t = requestAccess(NO_MANAGER, "Corporate (standard)");
        assertThat(t.status()).isEqualTo(TicketStatus.TRIAGE);
        assertThat(t.team().key()).isEqualTo("service_desk");
        assertThat(t.timeline()).extracting("type").contains("approver_missing");
        assertThat(repo.count()).isZero();
    }

    @Test
    void cancellingWithdrawsThePendingApproval() {
        TicketView t = requestAccess(ANANYA, "Corporate (standard)");
        tickets.act(t.id(), "cancel", new io.zerohop.triage.workflow.ActionRequest(t.version(), null, null, null, null, null, null, null,
                null), person(ANANYA));
        assertThat(repo.findById(approvalOf(t)).orElseThrow().getStatus()).isEqualTo(ApprovalStatus.CANCELLED);
        assertThat(approvals.inbox(person(ERIK), "pending")).isEmpty();
        assertThat(approvals.inbox(person(ERIK), "all")).hasSize(1);
    }

    @Test
    void resolvedTicketsAutoCloseAfterSeventyTwoHours() {
        TicketView t = requestAccess(ANANYA, "Corporate (standard)");
        approvals.decide(approvalOf(t), APPROVE, person(ERIK));
        clock.advance(Duration.ofHours(71));
        assertThat(autoClose.runOnce()).isZero();
        clock.advance(Duration.ofHours(1));
        assertThat(autoClose.runOnce()).isEqualTo(1);
        TicketView closed = tickets.get(t.id(), person(ANANYA));
        assertThat(closed.status()).isEqualTo(TicketStatus.CLOSED);
        assertThat(closed.outcome()).isEqualTo("auto_closed");
        assertThat(closed.allowedActions()).contains("reopen");
        assertThat(List.of(autoClose.runOnce())).containsExactly(0);
    }
}
