package io.zerohop.triage.workflow;

import static io.zerohop.triage.workflow.TicketStatus.AWAITING_APPROVAL;
import static io.zerohop.triage.workflow.TicketStatus.AWAITING_EMPLOYEE;
import static io.zerohop.triage.workflow.TicketStatus.CANCELLED;
import static io.zerohop.triage.workflow.TicketStatus.CLOSED;
import static io.zerohop.triage.workflow.TicketStatus.FULFILLING;
import static io.zerohop.triage.workflow.TicketStatus.IN_PROGRESS;
import static io.zerohop.triage.workflow.TicketStatus.QUEUED;
import static io.zerohop.triage.workflow.TicketStatus.RESOLVED;
import static io.zerohop.triage.workflow.TicketStatus.TRIAGE;

import java.util.EnumMap;
import java.util.EnumSet;
import java.util.Map;
import java.util.Set;

/**
 * Ticket lifecycle (docs/08 section 5.1). Pure: no Spring. CLOSED -> QUEUED exists only for the one-click reopen
 * within 7 days that doc 04 requires after the 72 h auto-close; SELF_RESOLVED and CANCELLED are terminal.
 */
public final class StateMachine {
    private static final Map<TicketStatus, Set<TicketStatus>> ALLOWED = new EnumMap<>(TicketStatus.class);

    static {
        ALLOWED.put(TRIAGE, EnumSet.of(QUEUED, AWAITING_APPROVAL, CANCELLED, RESOLVED));
        ALLOWED.put(QUEUED, EnumSet.of(IN_PROGRESS, QUEUED, TRIAGE, AWAITING_APPROVAL, CANCELLED, RESOLVED));
        ALLOWED.put(IN_PROGRESS, EnumSet.of(AWAITING_EMPLOYEE, AWAITING_APPROVAL, RESOLVED, QUEUED, TRIAGE));
        ALLOWED.put(AWAITING_EMPLOYEE, EnumSet.of(IN_PROGRESS, QUEUED, CANCELLED));
        ALLOWED.put(AWAITING_APPROVAL, EnumSet.of(FULFILLING, RESOLVED, CANCELLED));
        ALLOWED.put(FULFILLING, EnumSet.of(RESOLVED, QUEUED));
        ALLOWED.put(RESOLVED, EnumSet.of(CLOSED, QUEUED));
        ALLOWED.put(CLOSED, EnumSet.of(QUEUED));
    }

    private StateMachine() {
    }

    public static boolean isAllowed(TicketStatus from, TicketStatus to) {
        return ALLOWED.getOrDefault(from, Set.of()).contains(to);
    }

    public static void assertAllowed(TicketStatus from, TicketStatus to) {
        if (!isAllowed(from, to)) {
            throw new IllegalTransitionException(from, to);
        }
    }

    /** Moves the ticket, or throws {@link IllegalTransitionException}. */
    public static void transition(Ticket t, TicketStatus to) {
        assertAllowed(t.getStatus(), to);
        t.setStatus(to);
    }

    public static Set<TicketStatus> targets(TicketStatus from) {
        return Set.copyOf(ALLOWED.getOrDefault(from, Set.of()));
    }
}
