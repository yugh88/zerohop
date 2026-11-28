package io.zerohop.triage.intake;

import io.zerohop.triage.ml.dto.SelfService;
import io.zerohop.triage.ml.dto.Term;
import io.zerohop.triage.routing.Arm;
import io.zerohop.triage.routing.DecisionType;
import io.zerohop.triage.taxonomy.FieldDef;
import java.util.List;

/** docs/08 section 6 (plus {@code check}). In the control arm only analysisId, decision LEGACY, reason and arm are filled in. */
public record AnalyzeResponse(String analysisId, DecisionType decision, String reason, Arm arm, boolean inPilot, boolean mlAvailable,
                              Prediction prediction, TeamRef routedTeam, Question question, List<FieldDef> fields, boolean privileged,
                              PersonRef approver, List<GuidedFix> guidedFixes, List<Duplicate> duplicates, Check check,
                              java.util.Map<String, String> prefill) {

    public record Prediction(String intent, String intentLabel, double confidence, double threshold, int evidenceTokens, List<Top> top,
                             List<Term> explanation, String modelVersion) {
    }

    public record Top(String intent, String label, double p) {
    }

    public record TeamRef(String key, String label) {
    }

    public record PersonRef(String id, String name) {
    }

    public record Question(String prompt, List<Option> options) {
    }

    public record Option(String intent, String label, List<FieldDef> fields, boolean privileged) {
    }

    /** What the read-only diagnostics found, shown to the employee before they send (treatment arm, AUTO only). */
    public record Check(String source, List<String> findings, List<Advice> advice, Corrected corrected) {
    }

    public record Advice(String code, String label, String selfService) {
    }

    /** Diagnostics changed the route: routedTeam and fields already belong to this intent. */
    public record Corrected(String intent, String label, String because) {
    }

    public record GuidedFix(String id, String intent, String title, List<String> steps, SelfService selfService, double score) {
    }

    public record Duplicate(long ticketId, String ref, String text, String status, double score) {
    }
}
