package io.zerohop.triage.approvals;

/**
 * Port to the provisioning API (e.g. VPN group membership). Non-negotiable 1: implementations must refuse to run
 * unless an APPROVED approval exists for exactly this ticket and action. Idempotent by key.
 */
public interface ProvisioningPort {
    record Grant(long ticketId, String action, String idempotencyKey, String reference) {
    }

    Grant grant(long ticketId, String action, String idempotencyKey);
}
