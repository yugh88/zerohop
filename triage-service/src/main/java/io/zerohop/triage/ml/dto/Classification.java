package io.zerohop.triage.ml.dto;

import java.util.List;

/** Response of ml-service POST /v1/classify (see ml-service/zerohop_ml/api.py). */
public record Classification(String intent, double confidence, double threshold, boolean aboveThreshold, List<ScoredIntent> top,
                             List<String> conformalSet, int evidenceTokens, List<Term> explanation, String modelVersion,
                             double latencyMs) {
    public Classification {
        top = top == null ? List.of() : List.copyOf(top);
        conformalSet = conformalSet == null ? List.of() : List.copyOf(conformalSet);
        explanation = explanation == null ? List.of() : List.copyOf(explanation);
    }
}
