package io.zerohop.triage.ml.dto;

import java.util.List;

/** ml-service POST /v1/analyze: classification, guided fixes and duplicate similarity in one round trip. */
public record AnalyzeResult(Classification classification, List<KbArticle> guidedFixes, List<Similarity> similar) {
    public AnalyzeResult {
        guidedFixes = guidedFixes == null ? List.of() : List.copyOf(guidedFixes);
        similar = similar == null ? List.of() : List.copyOf(similar);
    }
}
