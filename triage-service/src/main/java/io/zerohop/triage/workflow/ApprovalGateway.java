package io.zerohop.triage.workflow;

import io.zerohop.triage.people.Person;

/**
 * Port to the approvals context, called inside the ticket's transaction when the final intent is privileged.
 * Implemented by approvals.ApprovalService (keeps workflow free of approval rules and avoids a bean cycle).
 */
public interface ApprovalGateway {
    /** Starts the approval and sets the ticket status (AWAITING_APPROVAL, or TRIAGE / RESOLVED when no approval is possible or needed). */
    void request(Ticket ticket, Person requester);

    /** The requester cancelled the ticket: withdraw the pending approval. */
    void cancel(Ticket ticket, Person actor);
}
