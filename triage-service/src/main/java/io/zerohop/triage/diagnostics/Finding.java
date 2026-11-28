package io.zerohop.triage.diagnostics;

import java.util.Map;

/** A diagnostic observation; severity "warn" is highlighted for the agent. */
public record Finding(String code, String message, String severity, Map<String, Object> evidence) {
    public Finding {
        evidence = evidence == null ? Map.of() : Map.copyOf(evidence);
    }
}
