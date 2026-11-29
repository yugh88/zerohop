package io.zerohop.triage.ml;

import io.zerohop.triage.ml.dto.AnalyzeResult;
import io.zerohop.triage.ml.dto.Candidate;
import io.zerohop.triage.ml.dto.Classification;
import io.zerohop.triage.ml.dto.KbArticle;
import io.zerohop.triage.ml.dto.ModelInfo;
import io.zerohop.triage.ml.dto.Similarity;
import java.util.List;
import java.util.Map;
import java.util.Optional;

/**
 * Port to ml-service. Every method degrades instead of failing: empty means "ML unavailable", and callers fall back
 * to LEGACY routing (non-negotiable 4: the desk never stops because the model is down).
 */
public interface MlClient {
    Optional<Classification> classify(String text);

    /** The intake path: classify + guided fixes + similarity to {@code candidates} in one request. */
    Optional<AnalyzeResult> analyze(String text, List<Candidate> candidates, int k);

    List<KbArticle> searchKb(String text, Map<String, Double> intentProbs, int k);

    List<Similarity> similar(String text, List<Candidate> candidates);

    Optional<ModelInfo> model();

    /** False while the circuit breaker is open. */
    boolean available();
}
