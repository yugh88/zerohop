package io.zerohop.triage.workflow;

/** A state change the ticket state machine does not allow. Rendered as 409 Conflict. */
public class IllegalTransitionException extends IllegalStateException {
    public IllegalTransitionException(TicketStatus from, TicketStatus to) {
        super("A ticket cannot go from " + from.db() + " to " + to.db());
    }
}
