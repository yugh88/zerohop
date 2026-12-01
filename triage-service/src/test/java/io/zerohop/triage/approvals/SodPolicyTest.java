package io.zerohop.triage.approvals;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class SodPolicyTest {
    @Test
    void assignedApproverWhoIsNeitherRequesterNorAssigneeMayDecide() {
        assertThat(SodPolicy.violations("mgr", "mgr", "emp", "agent")).isEmpty();
        assertThat(SodPolicy.violations("mgr", "mgr", "emp", null)).isEmpty();
    }

    @Test
    void someoneElseCannotDecide() {
        assertThat(SodPolicy.violations("other", "mgr", "emp", null)).containsExactly("Only the assigned approver can decide this request");
    }

    @Test
    void requesterCannotApproveOwnRequest() {
        assertThat(SodPolicy.violations("emp", "emp", "emp", null)).containsExactly("You cannot approve your own request");
    }

    @Test
    void assigneeCannotApprove() {
        assertThat(SodPolicy.violations("agent", "agent", "emp", "agent")).containsExactly("The support analyst working the ticket cannot approve it");
    }

    @Test
    void eligibility() {
        assertThat(SodPolicy.eligibleApprover("mgr", "emp", null)).isTrue();
        assertThat(SodPolicy.eligibleApprover("emp", "emp", null)).isFalse();
        assertThat(SodPolicy.eligibleApprover("agent", "emp", "agent")).isFalse();
        assertThat(SodPolicy.eligibleApprover(null, "emp", null)).isFalse();
    }
}
