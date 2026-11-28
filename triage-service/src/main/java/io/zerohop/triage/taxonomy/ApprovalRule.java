package io.zerohop.triage.taxonomy;

/** Who approves a privileged intent (approver = "manager") and the provisioning action prefix. */
public record ApprovalRule(String approver, String action) {
}
