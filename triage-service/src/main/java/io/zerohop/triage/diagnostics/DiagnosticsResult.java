package io.zerohop.triage.diagnostics;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

public record DiagnosticsResult(String source, Map<String, Object> data, List<Finding> findings, List<Recommendation> recommendations,
                                Optional<RoutingCorrection> correction) {
    public DiagnosticsResult {
        data = data == null ? Map.of() : Map.copyOf(data);
        findings = List.copyOf(findings);
        recommendations = List.copyOf(recommendations);
    }

    /** JSON stored on the ticket and shown to the agent (and to the employee). */
    public Map<String, Object> toMap() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("source", source);
        m.put("data", data);
        m.put("findings", findings);
        m.put("recommendations", recommendations);
        correction.ifPresent(c -> m.put("correction", c));
        return m;
    }
}
