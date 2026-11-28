package io.zerohop.triage.workflow;

import static io.zerohop.triage.workflow.TicketStatus.AWAITING_APPROVAL;
import static io.zerohop.triage.workflow.TicketStatus.AWAITING_EMPLOYEE;
import static io.zerohop.triage.workflow.TicketStatus.CANCELLED;
import static io.zerohop.triage.workflow.TicketStatus.CLOSED;
import static io.zerohop.triage.workflow.TicketStatus.FULFILLING;
import static io.zerohop.triage.workflow.TicketStatus.IN_PROGRESS;
import static io.zerohop.triage.workflow.TicketStatus.QUEUED;
import static io.zerohop.triage.workflow.TicketStatus.RESOLVED;
import static io.zerohop.triage.workflow.TicketStatus.SELF_RESOLVED;
import static io.zerohop.triage.workflow.TicketStatus.TRIAGE;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatCode;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.zerohop.triage.routing.Arm;
import java.time.Instant;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.EnumSource;
import org.junit.jupiter.params.provider.MethodSource;

class StateMachineTest {
    /** Every transition in docs/08 section 5.1, plus CLOSED -> QUEUED (one-click reopen, doc 04). */
    static Stream<Arguments> allowed() {
        return Stream.of(
                Arguments.of(TRIAGE, QUEUED), Arguments.of(TRIAGE, AWAITING_APPROVAL), Arguments.of(TRIAGE, CANCELLED),
                Arguments.of(TRIAGE, RESOLVED),
                Arguments.of(QUEUED, IN_PROGRESS), Arguments.of(QUEUED, QUEUED), Arguments.of(QUEUED, TRIAGE),
                Arguments.of(QUEUED, AWAITING_APPROVAL), Arguments.of(QUEUED, CANCELLED), Arguments.of(QUEUED, RESOLVED),
                Arguments.of(IN_PROGRESS, AWAITING_EMPLOYEE), Arguments.of(IN_PROGRESS, AWAITING_APPROVAL), Arguments.of(IN_PROGRESS, RESOLVED),
                Arguments.of(IN_PROGRESS, QUEUED), Arguments.of(IN_PROGRESS, TRIAGE),
                Arguments.of(AWAITING_EMPLOYEE, IN_PROGRESS), Arguments.of(AWAITING_EMPLOYEE, QUEUED), Arguments.of(AWAITING_EMPLOYEE, CANCELLED),
                Arguments.of(AWAITING_APPROVAL, FULFILLING), Arguments.of(AWAITING_APPROVAL, RESOLVED), Arguments.of(AWAITING_APPROVAL, CANCELLED),
                Arguments.of(FULFILLING, RESOLVED), Arguments.of(FULFILLING, QUEUED),
                Arguments.of(RESOLVED, CLOSED), Arguments.of(RESOLVED, QUEUED),
                Arguments.of(CLOSED, QUEUED));
    }

    static Stream<Arguments> forbidden() {
        return Stream.of(
                Arguments.of(TRIAGE, IN_PROGRESS), Arguments.of(TRIAGE, CLOSED), Arguments.of(QUEUED, FULFILLING), Arguments.of(QUEUED, CLOSED),
                Arguments.of(IN_PROGRESS, CANCELLED), Arguments.of(IN_PROGRESS, CLOSED), Arguments.of(AWAITING_EMPLOYEE, RESOLVED),
                Arguments.of(AWAITING_APPROVAL, QUEUED), Arguments.of(AWAITING_APPROVAL, IN_PROGRESS), Arguments.of(FULFILLING, CANCELLED),
                Arguments.of(RESOLVED, IN_PROGRESS), Arguments.of(RESOLVED, CANCELLED), Arguments.of(CLOSED, RESOLVED),
                Arguments.of(CLOSED, IN_PROGRESS));
    }

    @ParameterizedTest(name = "{0} -> {1} allowed")
    @MethodSource("allowed")
    void allowedTransitions(TicketStatus from, TicketStatus to) {
        assertThat(StateMachine.isAllowed(from, to)).isTrue();
        assertThatCode(() -> StateMachine.assertAllowed(from, to)).doesNotThrowAnyException();
    }

    @ParameterizedTest(name = "{0} -> {1} forbidden")
    @MethodSource("forbidden")
    void forbiddenTransitions(TicketStatus from, TicketStatus to) {
        assertThat(StateMachine.isAllowed(from, to)).isFalse();
        assertThatThrownBy(() -> StateMachine.assertAllowed(from, to)).isInstanceOf(IllegalTransitionException.class)
                .hasMessageContaining(from.db()).hasMessageContaining(to.db());
    }

    @ParameterizedTest
    @EnumSource(value = TicketStatus.class, names = {"SELF_RESOLVED", "CANCELLED"})
    void terminalStatesGoNowhere(TicketStatus terminal) {
        assertThat(StateMachine.targets(terminal)).isEmpty();
        for (TicketStatus to : TicketStatus.values()) {
            assertThat(StateMachine.isAllowed(terminal, to)).isFalse();
        }
    }

    @Test
    void closedOnlyReopens() {
        assertThat(StateMachine.targets(CLOSED)).containsExactly(QUEUED);
    }

    @Test
    void transitionMovesTheTicketOrLeavesItUntouched() {
        Ticket t = new Ticket("u", "x", "vpn_access", Arm.TREATMENT, Instant.EPOCH);
        t.setStatus(QUEUED);
        StateMachine.transition(t, IN_PROGRESS);
        assertThat(t.getStatus()).isEqualTo(IN_PROGRESS);
        assertThatThrownBy(() -> StateMachine.transition(t, SELF_RESOLVED)).isInstanceOf(IllegalTransitionException.class);
        assertThat(t.getStatus()).isEqualTo(IN_PROGRESS);
    }

    @Test
    void openStatesAreTheOnesBeforeResolution() {
        assertThat(TicketStatus.OPEN).containsExactlyInAnyOrder(TRIAGE, QUEUED, IN_PROGRESS, AWAITING_EMPLOYEE, AWAITING_APPROVAL, FULFILLING);
    }
}
