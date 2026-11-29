package io.zerohop.triage.admin;

import io.zerohop.triage.routing.Mode;
import java.util.Map;

/** Partial update of pilot settings; null fields are left unchanged. thresholdOverrides replaces the whole map. */
public record SettingsUpdate(Map<String, Mode> modes, Boolean killSwitch, Map<String, Double> thresholdOverrides, Double treatmentShare,
                             String queuePolicy) {
    public SettingsUpdate(Map<String, Mode> modes, Boolean killSwitch, Map<String, Double> thresholdOverrides, Double treatmentShare) {
        this(modes, killSwitch, thresholdOverrides, treatmentShare, null);
    }
}
