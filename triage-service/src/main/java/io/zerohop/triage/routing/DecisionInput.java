package io.zerohop.triage.routing;

import io.zerohop.triage.ml.dto.Classification;
import io.zerohop.triage.taxonomy.Taxonomy;
import java.util.Map;
import java.util.Optional;

public record DecisionInput(String text, String selectedCategory, Arm arm, Optional<Classification> classification,
                            Map<String, Mode> modes, boolean killSwitch, Map<String, Double> thresholdOverrides, Taxonomy taxonomy) {
    public DecisionInput {
        classification = classification == null ? Optional.empty() : classification;
        modes = modes == null ? Map.of() : Map.copyOf(modes);
        thresholdOverrides = thresholdOverrides == null ? Map.of() : Map.copyOf(thresholdOverrides);
    }

    public static DecisionInput of(String text, String selectedCategory, Arm arm, Optional<Classification> classification,
                                   PilotSettings settings, Taxonomy taxonomy) {
        return new DecisionInput(text, selectedCategory, arm, classification, settings.modes(), settings.killSwitch(),
                settings.thresholdOverrides(), taxonomy);
    }
}
