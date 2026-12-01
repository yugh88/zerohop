package io.zerohop.triage.approvals;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

/**
 * Separation of duties (doc 04), enforced in code: only the assigned approver may decide, and the approver is never
 * the requester nor the agent assigned to the ticket. Pure: no Spring.
 */
public final class SodPolicy {
    private SodPolicy() {
    }

    public static List<String> violations(String actorId, String assignedApproverId, String requesterId, String assigneeId) {
        List<String> v = new ArrayList<>();
        if (!Objects.equals(actorId, assignedApproverId)) {
            v.add("Only the assigned approver can decide this request");
        }
        if (Objects.equals(actorId, requesterId)) {
            v.add("You cannot approve your own request");
        }
        if (assigneeId != null && Objects.equals(actorId, assigneeId)) {
            v.add("The support analyst working the ticket cannot approve it");
        }
        return v;
    }

    /** Can this person be made the approver at all (creation and escalation)? */
    public static boolean eligibleApprover(String approverId, String requesterId, String assigneeId) {
        return approverId != null && !approverId.equals(requesterId) && !approverId.equals(assigneeId);
    }
}
