package io.zerohop.triage.intake;

import io.zerohop.triage.admin.AuditedSettingsService;
import io.zerohop.triage.common.Json;
import io.zerohop.triage.ml.MlClient;
import io.zerohop.triage.ml.dto.Classification;
import io.zerohop.triage.people.ArmLookup;
import io.zerohop.triage.people.Person;
import io.zerohop.triage.routing.Arm;
import io.zerohop.triage.routing.Decision;
import io.zerohop.triage.routing.DecisionInput;
import io.zerohop.triage.routing.DecisionPolicy;
import io.zerohop.triage.routing.DecisionType;
import io.zerohop.triage.routing.Mode;
import io.zerohop.triage.routing.ExperimentAssigner;
import io.zerohop.triage.routing.PilotSettings;
import io.zerohop.triage.taxonomy.Taxonomy;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.springframework.stereotype.Component;

/**
 * Runs the decision policy with the server's own view of arm, settings and classification. The client's decision is
 * never used (non-negotiable 3); a stored analysis only contributes the classification the employee was shown.
 */
@Component
public class RoutingEvaluator implements ArmLookup {
    private final MlClient ml;
    private final AnalysisStore store;
    private final AuditedSettingsService settings;
    private final DecisionPolicy policy;
    private final ExperimentAssigner assigner;
    private final Taxonomy taxonomy;
    private final QuestionNarrower narrower;

    public RoutingEvaluator(MlClient ml, AnalysisStore store, AuditedSettingsService settings, DecisionPolicy policy,
                            ExperimentAssigner assigner, Taxonomy taxonomy, QuestionNarrower narrower) {
        this.ml = ml;
        this.store = store;
        this.settings = settings;
        this.policy = policy;
        this.assigner = assigner;
        this.taxonomy = taxonomy;
        this.narrower = narrower;
    }

    public Arm armOf(Person person) {
        return assigner.arm(person.getId(), settings.current().treatmentShare());
    }

    @Override
    public String armOf(String personId) {
        return assigner.arm(personId, settings.current().treatmentShare()).name();
    }

    /** Decides on a fresh classification (analysis while the employee types). Nothing is stored. */
    public Evaluation decideFresh(Person requester, String text, String selectedCategory, Optional<Classification> c) {
        return decide(null, requester, text, selectedCategory, c);
    }

    /** Stores what the employee was shown for 24 h and returns the evaluation with its analysisId. */
    public Evaluation store(Person requester, String text, String selectedCategory, Evaluation e, Map<String, Object> extra) {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("arm", e.arm().db());
        result.put("classification", e.classification().orElse(null));
        result.put("decision", e.decision());
        result.putAll(extra);
        @SuppressWarnings("unchecked")
        Map<String, Object> json = Json.convert(result, Map.class);
        String id = store.save(requester.getId(), text, selectedCategory, json).getId();
        return new Evaluation(id, e.arm(), e.classification(), e.decision(), e.settings());
    }

    /** Re-decides at ticket creation. Reuses the analysis' classification when it is the requester's and the text is unchanged. */
    public Evaluation reevaluate(Person requester, String text, String selectedCategory, String analysisId) {
        Optional<Analysis> analysis = store.find(analysisId, requester.getId()).filter(a -> a.getText().equals(text));
        Optional<Classification> c = analysis.isPresent() ? storedClassification(analysis.get()) : ml.classify(text);
        return decide(analysis.map(Analysis::getId).orElse(null), requester, text, selectedCategory, c);
    }

    public Optional<Analysis> analysis(String analysisId, Person requester) {
        return store.find(analysisId, requester.getId());
    }

    public static Optional<Classification> storedClassification(Analysis a) {
        Object c = a.getResult().get("classification");
        return c == null ? Optional.empty() : Optional.of(Json.convert(c, Classification.class));
    }

    @SuppressWarnings("unchecked")
    public static List<Map<String, Object>> storedGuidedFixes(Analysis a) {
        Object fixes = a.getResult().get("guidedFixes");
        return fixes instanceof List<?> l ? (List<Map<String, Object>>) l : List.of();
    }

    private Evaluation decide(String analysisId, Person requester, String text, String selectedCategory, Optional<Classification> c) {
        PilotSettings s = settings.current();
        Arm arm = assigner.arm(requester.getId(), s.treatmentShare());
        Decision d = policy.decide(DecisionInput.of(text, selectedCategory, arm, c, s, taxonomy));
        if (d.type() == DecisionType.ASK) {
            // Answer the question from the employee's own diagnostics where the taxonomy's rules can (treatment only:
            // the control arm never gets ASK).
            String modeKey = taxonomy.findIntent(d.intent()).filter(i -> i.pilot()).map(i -> i.category())
                    .orElse(taxonomy.categoryOrFallback(selectedCategory));
            d = narrower.narrow(d, requester.getId(), s.modes().getOrDefault(modeKey, Mode.LEGACY));
        }
        return new Evaluation(analysisId, arm, c, d, s);
    }

    public Decision confirm(Decision ask, String confirmedIntent) {
        return policy.confirm(ask, confirmedIntent, taxonomy);
    }
}
