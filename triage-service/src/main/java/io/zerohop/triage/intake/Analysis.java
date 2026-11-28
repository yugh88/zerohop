package io.zerohop.triage.intake;

import io.zerohop.triage.common.JsonMapConverter;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;

/** Short-lived snapshot of an intake analysis (24 h TTL), so create can reuse the classification. */
@Entity
@Table(name = "analyses")
public class Analysis {
    @Id
    private String id;
    @Column(name = "requester_id", nullable = false)
    private String requesterId;
    @Column(nullable = false, columnDefinition = "text")
    private String text;
    @Column(name = "selected_category")
    private String selectedCategory;
    @Convert(converter = JsonMapConverter.class)
    @Column(nullable = false, columnDefinition = "text")
    private Map<String, Object> result = new LinkedHashMap<>();
    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected Analysis() {
    }

    public Analysis(String id, String requesterId, String text, String selectedCategory, Map<String, Object> result, Instant createdAt) {
        this.id = id;
        this.requesterId = requesterId;
        this.text = text;
        this.selectedCategory = selectedCategory;
        this.result = new LinkedHashMap<>(result);
        this.createdAt = createdAt;
    }

    public String getId() { return id; }
    public String getRequesterId() { return requesterId; }
    public String getText() { return text; }
    public String getSelectedCategory() { return selectedCategory; }
    public Map<String, Object> getResult() { return result; }
    public Instant getCreatedAt() { return createdAt; }
}
