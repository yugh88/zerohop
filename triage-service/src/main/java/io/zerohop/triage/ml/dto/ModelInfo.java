package io.zerohop.triage.ml.dto;

import java.util.List;
import java.util.Map;

/** ml-service GET /v1/model: version, fitted thresholds, class priors (for drift) and evaluation summary. */
public record ModelInfo(String modelVersion, List<String> intents, Map<String, Double> thresholds, Double temperature,
                        Double conformalAlpha, Double targetPrecision, Map<String, Double> classPriors, Map<String, Object> evaluation) {
    public ModelInfo {
        intents = intents == null ? List.of() : List.copyOf(intents);
        thresholds = thresholds == null ? Map.of() : Map.copyOf(thresholds);
        classPriors = classPriors == null ? Map.of() : Map.copyOf(classPriors);
        evaluation = evaluation == null ? Map.of() : evaluation;
    }
}
