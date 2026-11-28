package io.zerohop.triage.intake;

import io.zerohop.triage.ml.dto.Classification;
import io.zerohop.triage.routing.Arm;
import io.zerohop.triage.routing.Decision;
import io.zerohop.triage.routing.PilotSettings;
import java.util.Optional;

/** Server-side routing evaluation: arm, classification (may be absent = ML down) and the policy's decision. */
public record Evaluation(String analysisId, Arm arm, Optional<Classification> classification, Decision decision, PilotSettings settings) {
    public boolean mlAvailable() {
        return classification.isPresent();
    }
}
