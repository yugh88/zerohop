package io.zerohop.triage.approvals;

/** Provisioning was attempted without a matching approved approval. Never caught as a "failure to retry". */
public class ProvisioningRefusedException extends RuntimeException {
    public ProvisioningRefusedException(String message) {
        super(message);
    }
}
