package io.zerohop.triage.workflow;

import io.zerohop.triage.common.JsonMapConverter;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;

/** Append-only audit record and KPI source. Never updated or deleted. */
@Entity
@Table(name = "ticket_events")
public class TicketEvent {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    @Column(name = "ticket_id", nullable = false, updatable = false)
    private Long ticketId;
    @Column(nullable = false, updatable = false)
    private Instant at;
    @Column(name = "actor_id", nullable = false, updatable = false)
    private String actorId;
    @Column(nullable = false, updatable = false)
    private String type;
    @Convert(converter = JsonMapConverter.class)
    @Column(columnDefinition = "text", updatable = false)
    private Map<String, Object> data = new LinkedHashMap<>();

    protected TicketEvent() {
    }

    public TicketEvent(Long ticketId, Instant at, String actorId, String type, Map<String, Object> data) {
        this.ticketId = ticketId;
        this.at = at;
        this.actorId = actorId;
        this.type = type;
        this.data = data == null ? new LinkedHashMap<>() : new LinkedHashMap<>(data);
    }

    public Long getId() { return id; }
    public Long getTicketId() { return ticketId; }
    public Instant getAt() { return at; }
    public String getActorId() { return actorId; }
    public String getType() { return type; }
    public Map<String, Object> getData() { return data == null ? Map.of() : data; }
}
