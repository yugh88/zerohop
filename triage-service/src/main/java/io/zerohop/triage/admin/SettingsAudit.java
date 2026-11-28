package io.zerohop.triage.admin;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;

/** Append-only record of every admin setting change. */
@Entity
@Table(name = "settings_audit")
public class SettingsAudit {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    @Column(nullable = false, updatable = false)
    private Instant at;
    @Column(name = "actor_id", nullable = false, updatable = false)
    private String actorId;
    @Column(nullable = false, updatable = false)
    private String key;
    @Column(name = "old_value", columnDefinition = "text", updatable = false)
    private String oldValue;
    @Column(name = "new_value", nullable = false, columnDefinition = "text", updatable = false)
    private String newValue;

    protected SettingsAudit() {
    }

    public SettingsAudit(Instant at, String actorId, String key, String oldValue, String newValue) {
        this.at = at;
        this.actorId = actorId;
        this.key = key;
        this.oldValue = oldValue;
        this.newValue = newValue;
    }

    public Long getId() { return id; }
    public Instant getAt() { return at; }
    public String getActorId() { return actorId; }
    public String getKey() { return key; }
    public String getOldValue() { return oldValue; }
    public String getNewValue() { return newValue; }
}
