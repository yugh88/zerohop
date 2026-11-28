package io.zerohop.triage.events;

/** In-process notification that an outbox event was relayed (consumers dedupe on eventId: at-least-once). */
public record TicketEventPublished(String eventId, long ticketId, String type, String payload) {
}
