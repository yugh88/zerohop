package io.zerohop.triage.events;

import io.zerohop.triage.common.Json;
import io.zerohop.triage.workflow.EtaService;
import io.zerohop.triage.workflow.Ticket;
import io.zerohop.triage.workflow.TicketEvent;
import io.zerohop.triage.workflow.TicketEventRepository;
import java.time.Clock;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

/** Writes the append-only ticket event and its outbox row in the caller's transaction (both or neither). */
@Component
public class EventRecorder {
    public static final String SYSTEM = "system";

    public static final String STATUS_NOTIFIED = "ticket_status_notified";

    private final TicketEventRepository events;
    private final OutboxRepository outbox;
    private final Clock clock;
    private final ObjectProvider<EtaService> eta;
    private final ObjectProvider<OutboxRelay> relay;
    private final boolean wakeOnCommit;

    public EventRecorder(TicketEventRepository events, OutboxRepository outbox, Clock clock, ObjectProvider<EtaService> eta,
                         ObjectProvider<OutboxRelay> relay, @Value("${zerohop.outbox.wake-on-commit:true}") boolean wakeOnCommit) {
        this.events = events;
        this.outbox = outbox;
        this.clock = clock;
        this.eta = eta;
        this.relay = relay;
        this.wakeOnCommit = wakeOnCommit;
    }

    /**
     * Records the event; if the ticket's status changed since it was loaded, also records one
     * {@value #STATUS_NOTIFIED} event (with the ETA) for the Teams/e-mail notification adapter and the in-app updates.
     */
    @Transactional(propagation = Propagation.MANDATORY)
    public TicketEvent record(Ticket ticket, String actorId, String type, Map<String, Object> data) {
        TicketEvent e = write(ticket, actorId, type, data);
        if (ticket.takeStatusChange()) {
            Map<String, Object> note = new LinkedHashMap<>();
            note.put("status", ticket.getStatus().db());
            EtaService service = eta.getIfAvailable();
            if (service != null) {
                service.eta(ticket).ifPresent(x -> {
                    if (x.at() != null) {
                        note.put("etaAt", x.at().toString());
                    }
                    if (x.text() != null) {
                        note.put("etaText", x.text());
                    }
                });
            }
            write(ticket, SYSTEM, STATUS_NOTIFIED, note);
        }
        return e;
    }

    private TicketEvent write(Ticket ticket, String actorId, String type, Map<String, Object> data) {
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
        // Publish right after commit instead of waiting for the next poll (PostgreSQL also wakes other replicas via NOTIFY).
        if (wakeOnCommit && TransactionSynchronizationManager.isSynchronizationActive()) {
            TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    OutboxRelay r = relay.getIfAvailable();
                    if (r != null) {
                        r.wake();
                    }
                }
            });
        }
        return event;
    }
}
