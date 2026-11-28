package io.zerohop.triage.events;

import io.zerohop.triage.common.Json;
import io.zerohop.triage.workflow.Ticket;
import io.zerohop.triage.workflow.TicketEvent;
import io.zerohop.triage.workflow.TicketEventRepository;
import java.time.Clock;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

/** Writes the append-only ticket event and its outbox row in the caller's transaction (both or neither). */
@Component
public class EventRecorder {
    public static final String SYSTEM = "system";

    private final TicketEventRepository events;
    private final OutboxRepository outbox;
    private final Clock clock;

    public EventRecorder(TicketEventRepository events, OutboxRepository outbox, Clock clock) {
        this.events = events;
        this.outbox = outbox;
        this.clock = clock;
    }

    @Transactional(propagation = Propagation.MANDATORY)
    public TicketEvent record(Ticket ticket, String actorId, String type, Map<String, Object> data) {
        Instant at = clock.instant();
        TicketEvent event = events.save(new TicketEvent(ticket.getId(), at, actorId, type, data));
        String eventId = UUID.randomUUID().toString();
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("eventId", eventId);
        payload.put("ticketId", ticket.getId());
        payload.put("ref", ticket.getRef());
        payload.put("type", type);
        payload.put("at", at.toString());
        payload.put("actor", actorId);
        payload.put("status", ticket.getStatus() == null ? null : ticket.getStatus().db());
        payload.put("team", ticket.getTeam());
        payload.put("data", data == null ? Map.of() : data);
        outbox.save(new OutboxEvent(eventId, ticket.getId(), type, Json.write(payload), at));
        return event;
    }
}
