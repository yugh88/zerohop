package io.zerohop.triage.workflow;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;

/** Training signal: every re-route (and every human triage) with its reason code. */
@Entity
@Table(name = "reroute_feedback")
public class RerouteFeedback {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    @Column(name = "ticket_id", nullable = false)
    private Long ticketId;
    @Column(nullable = false)
    private Instant at;
    @Column(name = "by_id", nullable = false)
    private String byId;
    @Column(name = "from_team", nullable = false)
    private String fromTeam;
    @Column(name = "to_team", nullable = false)
    private String toTeam;
    @Column(name = "from_intent")
    private String fromIntent;
    @Column(name = "to_intent")
    private String toIntent;
    @Column(nullable = false)
    private String reason;
    @Column(nullable = false, columnDefinition = "text")
    private String text;
    @Column(name = "routing_decision", nullable = false)
    private String routingDecision;
    @Column(name = "model_confidence")
    private Double modelConfidence;

    protected RerouteFeedback() {
    }

    public RerouteFeedback(Long ticketId, Instant at, String byId, String fromTeam, String toTeam, String fromIntent, String toIntent,
                           String reason, String text, String routingDecision, Double modelConfidence) {
        this.ticketId = ticketId;
        this.at = at;
        this.byId = byId;
        this.fromTeam = fromTeam;
        this.toTeam = toTeam;
        this.fromIntent = fromIntent;
        this.toIntent = toIntent;
        this.reason = reason;
        this.text = text;
        this.routingDecision = routingDecision;
        this.modelConfidence = modelConfidence;
    }

    public Long getId() { return id; }
    public Long getTicketId() { return ticketId; }
    public Instant getAt() { return at; }
    public String getById() { return byId; }
    public String getFromTeam() { return fromTeam; }
    public String getToTeam() { return toTeam; }
    public String getFromIntent() { return fromIntent; }
    public String getToIntent() { return toIntent; }
    public String getReason() { return reason; }
    public String getText() { return text; }
    public String getRoutingDecision() { return routingDecision; }
    public Double getModelConfidence() { return modelConfidence; }
}
