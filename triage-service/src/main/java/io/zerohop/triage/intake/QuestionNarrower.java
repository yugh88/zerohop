package io.zerohop.triage.intake;

import io.zerohop.triage.diagnostics.DiagnosticsService;
import io.zerohop.triage.routing.Decision;
import io.zerohop.triage.routing.DecisionType;
import io.zerohop.triage.routing.Mode;
import io.zerohop.triage.taxonomy.QuestionRule;
import io.zerohop.triage.taxonomy.Taxonomy;
import java.util.ArrayList;
import java.util.List;
import org.springframework.stereotype.Component;

/**
 * Diagnostics before the question (treatment arm): the taxonomy's question rules use the employee's read-only identity
 * and endpoint checks to decide or narrow the options. One option left → routed automatically (reason
 * "diagnostics_disambiguated"; a suggested triage in ASSIST mode). Several left → the question with fewer options.
 */
@Component
public class QuestionNarrower {
    static final String DISAMBIGUATED = "diagnostics_disambiguated";
    static final String NARROWED = "diagnostics_narrowed";

    private final DiagnosticsService diagnostics;
    private final Taxonomy taxonomy;

    public QuestionNarrower(DiagnosticsService diagnostics, Taxonomy taxonomy) {
        this.diagnostics = diagnostics;
        this.taxonomy = taxonomy;
    }

    public Decision narrow(Decision ask, String employeeId, Mode mode) {
        if (ask.type() != DecisionType.ASK) {
            return ask;
        }
        List<String> options = new ArrayList<>(ask.options());
        for (QuestionRule r : taxonomy.questionRules()) {
            if (!options.containsAll(r.requires()) || (!r.anyOf().isEmpty() && r.anyOf().stream().noneMatch(options::contains))
                    || (r.minOptions() != null && options.size() < r.minOptions())) {
                continue;
            }
            if (!diagnostics.holds(r.source(), r.check(), employeeId)) {
                continue;
            }
            if (r.decide() != null) {
                options = new ArrayList<>(List.of(r.decide()));
                break;
            }
            options.removeAll(r.drop());
        }
        if (options.size() == 1) {
            String intent = options.get(0);
            if (mode == Mode.ASSIST) {
                return new Decision(DecisionType.TRIAGE, intent, taxonomy.routing().triageTeam(), List.of(intent), ask.inPilot(), "assist");
            }
            return new Decision(DecisionType.AUTO, intent, taxonomy.intent(intent).team(), ask.options(), ask.inPilot(), DISAMBIGUATED);
        }
        if (options.size() < ask.options().size() && !options.isEmpty()) {
            return new Decision(DecisionType.ASK, options.contains(ask.intent()) ? ask.intent() : options.get(0), null, options, ask.inPilot(),
                    NARROWED);
        }
        return ask;
    }
}
