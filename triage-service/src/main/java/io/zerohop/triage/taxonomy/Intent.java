package io.zerohop.triage.taxonomy;

import java.util.List;

public record Intent(String key, String label, String category, String team, Double expectedWorkH, boolean privileged, boolean pilot,
                     String question, ApprovalRule approval, String diagnostics, List<DiagnosticRule> diagnosticRules,
                     List<FieldDef> fields) {
    public Intent {
        fields = fields == null ? List.of() : List.copyOf(fields);
        diagnosticRules = diagnosticRules == null ? List.of() : List.copyOf(diagnosticRules);
    }

    public boolean needsApproval() {
        return privileged && approval != null;
    }
}
