package io.zerohop.triage.workflow;

import io.zerohop.triage.common.JsonMapConverter;
import io.zerohop.triage.routing.Arm;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;

/** Current state of a request. History lives in the append-only ticket_events table. */
@Entity
@Table(name = "tickets")
public class Ticket {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    @Column(name = "requester_id", nullable = false)
    private String requesterId;
    @Column(nullable = false, columnDefinition = "text")
    private String text;
    @Column(name = "selected_category", nullable = false)
    private String selectedCategory;
    private String intent;
    @Column(nullable = false)
    private String category;
    @Column(nullable = false)
    private String team;
    @Column(nullable = false)
    private TicketStatus status;
    @Column(nullable = false)
    private Arm arm;
    private boolean pilot;
    private boolean privileged;
    @Column(name = "routing_decision", nullable = false)
    private String routingDecision;
    @Convert(converter = JsonMapConverter.class)
    @Column(columnDefinition = "text")
    private Map<String, Object> prediction = new LinkedHashMap<>();
    @Convert(converter = JsonMapConverter.class)
    @Column(columnDefinition = "text")
    private Map<String, Object> fields = new LinkedHashMap<>();
    @Convert(converter = JsonMapConverter.class)
    @Column(columnDefinition = "text")
    private Map<String, Object> diagnostics = new LinkedHashMap<>();
    @Column(name = "assignee_id")
    private String assigneeId;
    private int priority = 3;
    @Column(name = "reroute_count")
    private int rerouteCount;
    @Column(name = "reopen_count")
    private int reopenCount;
    @Column(name = "duplicate_count")
    private int duplicateCount;
    private String outcome;
    private Integer csat;
    @Column(name = "created_at", nullable = false)
    private Instant createdAt;
    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;
    @Column(name = "first_assigned_at")
    private Instant firstAssignedAt;
    @Column(name = "resolved_at")
    private Instant resolvedAt;
    @Column(name = "closed_at")
    private Instant closedAt;
    @Column(name = "sla_due_at")
    private Instant slaDueAt;
    @Column(name = "idempotency_key", unique = true)
    private String idempotencyKey;
    private boolean seeded;
    @Version
    private int version;
    /** Last status the employee was notified about (not persisted: set on load, so only changes notify). */
    @jakarta.persistence.Transient
    private TicketStatus notifiedStatus;

    @jakarta.persistence.PostLoad
    void rememberLoadedStatus() {
        this.notifiedStatus = status;
    }

    /** Take next claims with a SQL update; the reloaded ticket must still notify the QUEUED -> IN_PROGRESS change. */
    void rememberQueuedBeforeClaim() {
        this.notifiedStatus = TicketStatus.QUEUED;
    }

    /** True once per new status: the caller sends the status notification. */
    public boolean takeStatusChange() {
        if (status == null || status == notifiedStatus) {
            return false;
        }
        notifiedStatus = status;
        return true;
    }

    protected Ticket() {
    }

    public Ticket(String requesterId, String text, String selectedCategory, Arm arm, Instant now) {
        this.requesterId = requesterId;
        this.text = text;
        this.selectedCategory = selectedCategory;
        this.arm = arm;
        this.createdAt = now;
        this.updatedAt = now;
    }

    public static String refOf(long id) {
        return "ZH-" + (10000 + id);
    }

    public String getRef() {
        return id == null ? null : refOf(id);
    }

    public boolean isOpen() {
        return status != null && status.isOpen();
    }

    public void touch(Instant now) { this.updatedAt = now; }

    public Long getId() { return id; }
    public String getRequesterId() { return requesterId; }
    public String getText() { return text; }
    public String getSelectedCategory() { return selectedCategory; }
    public String getIntent() { return intent; }
    public void setIntent(String intent) { this.intent = intent; }
    public String getCategory() { return category; }
    public void setCategory(String category) { this.category = category; }
    public String getTeam() { return team; }
    public void setTeam(String team) { this.team = team; }
    public TicketStatus getStatus() { return status; }
    public void setStatus(TicketStatus status) { this.status = status; }
    public Arm getArm() { return arm; }
    public boolean isPilot() { return pilot; }
    public void setPilot(boolean pilot) { this.pilot = pilot; }
    public boolean isPrivileged() { return privileged; }
    public void setPrivileged(boolean privileged) { this.privileged = privileged; }
    public String getRoutingDecision() { return routingDecision; }
    public void setRoutingDecision(String routingDecision) { this.routingDecision = routingDecision; }
    public Map<String, Object> getPrediction() { return prediction == null ? Map.of() : prediction; }
    public void setPrediction(Map<String, Object> prediction) { this.prediction = new LinkedHashMap<>(prediction); }
    public Map<String, Object> getFields() { return fields == null ? Map.of() : fields; }
    public void setFields(Map<String, Object> fields) { this.fields = new LinkedHashMap<>(fields); }
    public Map<String, Object> getDiagnostics() { return diagnostics == null ? Map.of() : diagnostics; }
    public void setDiagnostics(Map<String, Object> diagnostics) { this.diagnostics = new LinkedHashMap<>(diagnostics); }
    public String getAssigneeId() { return assigneeId; }
    public void setAssigneeId(String assigneeId) { this.assigneeId = assigneeId; }
    public int getPriority() { return priority; }
    public void setPriority(int priority) { this.priority = priority; }
    public int getRerouteCount() { return rerouteCount; }
    public void incrementRerouteCount() { this.rerouteCount++; }
    public int getReopenCount() { return reopenCount; }
    public void incrementReopenCount() { this.reopenCount++; }
    public int getDuplicateCount() { return duplicateCount; }
    public void incrementDuplicateCount() { this.duplicateCount++; }
    public String getOutcome() { return outcome; }
    public void setOutcome(String outcome) { this.outcome = outcome; }
    public Integer getCsat() { return csat; }
    public void setCsat(Integer csat) { this.csat = csat; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }
    public Instant getFirstAssignedAt() { return firstAssignedAt; }
    public void setFirstAssignedAt(Instant firstAssignedAt) { this.firstAssignedAt = firstAssignedAt; }
    public Instant getResolvedAt() { return resolvedAt; }
    public void setResolvedAt(Instant resolvedAt) { this.resolvedAt = resolvedAt; }
    public Instant getClosedAt() { return closedAt; }
    public void setClosedAt(Instant closedAt) { this.closedAt = closedAt; }
    public Instant getSlaDueAt() { return slaDueAt; }
    public void setSlaDueAt(Instant slaDueAt) { this.slaDueAt = slaDueAt; }
    public String getIdempotencyKey() { return idempotencyKey; }
    public void setIdempotencyKey(String idempotencyKey) { this.idempotencyKey = idempotencyKey; }
    public boolean isSeeded() { return seeded; }
    public int getVersion() { return version; }
}
