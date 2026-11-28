package io.zerohop.triage.routing;

import java.time.Instant;
import java.util.Map;

/** Snapshot of the admin settings the routing policy reads. Loaded and audited by the admin package. */
public record PilotSettings(Map<String, Mode> modes, boolean killSwitch, Map<String, Double> thresholdOverrides, double treatmentShare,
                            Instant pilotStart) {
    public PilotSettings {
        modes = modes == null ? Map.of() : Map.copyOf(modes);
        thresholdOverrides = thresholdOverrides == null ? Map.of() : Map.copyOf(thresholdOverrides);
    }
}
