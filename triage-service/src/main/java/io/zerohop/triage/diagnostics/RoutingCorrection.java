package io.zerohop.triage.diagnostics;

import java.util.Map;

/** Diagnostics showed the ticket is really about another intent (doc 03 C9). */
public record RoutingCorrection(String fromIntent, String toIntent, String finding, Map<String, Object> evidence) {
    public RoutingCorrection {
        evidence = evidence == null ? Map.of() : Map.copyOf(evidence);
    }
}
