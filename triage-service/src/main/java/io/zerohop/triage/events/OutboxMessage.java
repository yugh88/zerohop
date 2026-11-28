package io.zerohop.triage.events;

public record OutboxMessage(long id, String eventId, long aggregateId, String type, String payload) {
}
