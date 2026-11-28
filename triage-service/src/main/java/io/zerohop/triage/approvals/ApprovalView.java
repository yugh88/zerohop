package io.zerohop.triage.approvals;

import java.time.Instant;
import java.util.Map;

/** What the approver sees: who, what, why, and the pre-checks (docs/09 section 4.5). */
public record ApprovalView(long id, long ticketId, String ref, Person requester, String action, String profile, String businessReason,
                           String neededUntil, String ticketText, Map<String, Object> checks, String approverRelation, String status,
                           Instant requestedAt, Instant remindedAt, Instant decidedAt, String reason, int escalationLevel,
                           String ticketStatus) {
    public record Person(String id, String name, String title) {
    }
}
