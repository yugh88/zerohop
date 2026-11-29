package io.zerohop.triage.workflow;

import io.zerohop.triage.routing.Arm;
import java.time.Instant;
import java.util.List;
import java.util.Map;

/** API representation of a ticket. {@code allowedActions} is computed from the viewer's role and the status. */
public record TicketView(long id, String ref, String text, String selectedCategory, String selectedCategoryLabel, String intent,
                         String intentLabel, String category, String categoryLabel, TeamRef team, TicketStatus status, Arm arm,
                         boolean pilot, boolean privileged, String routingDecision, Map<String, Object> prediction,
                         Map<String, Object> fields, Map<String, Object> diagnostics, PersonRef requester, PersonRef assignee,
                         int priority, int rerouteCount, int reopenCount, int duplicateCount, String outcome, Integer csat,
                         Instant createdAt, Instant updatedAt, Instant firstAssignedAt, Instant resolvedAt, Instant closedAt,
                         Instant slaDueAt, int version, List<String> allowedActions, List<TimelineEntry> timeline,
                         ApprovalSummary approval, Double expectedWorkH, Instant etaAt, String etaText) {

    public record TeamRef(String key, String label) {
    }

    public record PersonRef(String id, String name, String title) {
    }

    public record TimelineEntry(long id, Instant at, String actorId, String actorName, String type, Map<String, Object> data) {
    }

    public record ApprovalSummary(long id, String status, PersonRef approver, String action, Instant requestedAt, Instant decidedAt,
                                  String reason, int escalationLevel, Map<String, Object> checks) {
    }
}
