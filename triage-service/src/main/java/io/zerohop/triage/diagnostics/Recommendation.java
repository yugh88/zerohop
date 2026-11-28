package io.zerohop.triage.diagnostics;

/** A suggested next step; selfService names an allow-listed remediation the employee can run. */
public record Recommendation(String code, String label, String selfService) {
}
