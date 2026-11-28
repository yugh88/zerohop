package io.zerohop.triage.workflow;

/** Body of POST /api/tickets/{id}/actions/{action}. {@code version} guards against lost updates (optimistic lock). */
public record ActionRequest(Integer version, String message, String intent, String toTeam, String toIntent, String reason, String note,
                            String resolution, Integer csat) {
}
