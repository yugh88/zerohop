package io.zerohop.triage.approvals;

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

/** A human decision on a privileged action, tied to exactly one ticket and one action. */
@Entity
@Table(name = "approvals")
public class Approval {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    @Column(name = "ticket_id", nullable = false)
    private Long ticketId;
    @Column(name = "approver_id", nullable = false)
    private String approverId;
    @Column(nullable = false)
    private String action;
    @Column(nullable = false)
    private ApprovalStatus status;
    @Column(name = "escalation_level")
    private int escalationLevel;
    @Column(name = "requested_at", nullable = false)
    private Instant requestedAt;
    @Column(name = "reminded_at")
    private Instant remindedAt;
    @Column(name = "decided_at")
    private Instant decidedAt;
    @Column(name = "delegated_at")
    private Instant delegatedAt;
    @Column(columnDefinition = "text")
    private String reason;
    @Convert(converter = JsonMapConverter.class)
    @Column(columnDefinition = "text")
    private Map<String, Object> checks = new LinkedHashMap<>();

    protected Approval() {
    }

    public Approval(Long ticketId, String approverId, String action, Instant requestedAt, Map<String, Object> checks) {
        this.ticketId = ticketId;
        this.approverId = approverId;
        this.action = action;
        this.status = ApprovalStatus.PENDING;
        this.requestedAt = requestedAt;
        this.checks = new LinkedHashMap<>(checks);
    }

    public boolean isPending() {
        return status == ApprovalStatus.PENDING;
    }

    public void decide(ApprovalStatus decision, String reason, Instant at) {
        this.status = decision;
        this.reason = reason;
        this.decidedAt = at;
    }

    public void escalateTo(String newApproverId) {
        this.approverId = newApproverId;
        this.escalationLevel++;
    }

    public Long getId() { return id; }
    public Long getTicketId() { return ticketId; }
    public String getApproverId() { return approverId; }
    public String getAction() { return action; }
    public ApprovalStatus getStatus() { return status; }
    public void setStatus(ApprovalStatus status) { this.status = status; }
    public int getEscalationLevel() { return escalationLevel; }
    public Instant getRequestedAt() { return requestedAt; }
    public Instant getRemindedAt() { return remindedAt; }
    public void setRemindedAt(Instant remindedAt) { this.remindedAt = remindedAt; }
    public Instant getDecidedAt() { return decidedAt; }
    public Instant getDelegatedAt() { return delegatedAt; }
    public String getReason() { return reason; }
    public Map<String, Object> getChecks() { return checks == null ? Map.of() : checks; }
}
