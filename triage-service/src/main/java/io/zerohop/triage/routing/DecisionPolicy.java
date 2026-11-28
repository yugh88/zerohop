package io.zerohop.triage.routing;

import io.zerohop.triage.ml.dto.Classification;
import io.zerohop.triage.ml.dto.ScoredIntent;
import io.zerohop.triage.taxonomy.Intent;
import io.zerohop.triage.taxonomy.Taxonomy;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

/**
 * The routing decision (docs/08 section 4.3, doc 03 section 4). Pure function: no I/O, no Spring, no clock.
 * Re-evaluated server-side on every ticket creation; a decision sent by the client is never trusted.
 */
public final class DecisionPolicy {
    static final int MIN_EVIDENCE_TOKENS = 3;
    static final double MIN_OPTION_P = 0.05;
    static final int MAX_MODEL_OPTIONS = 3;
    static final int MAX_OPTIONS = 4;
    static final double SINGLE_OPTION_CONFIDENCE = 0.90;

    private final SafetyRules safetyRules = new SafetyRules();

    public Decision decide(DecisionInput in) {
        Taxonomy tax = in.taxonomy();
        String selected = in.selectedCategory();
        String legacyTeam = tax.legacyTeam(selected);
        boolean selectedIsPilot = tax.isPilotCategory(selected);

        // 1. deterministic safety overrides
        if (safetyRules.matches(in.text())) {
            return new Decision(DecisionType.RULE, null, tax.routing().securityTeam(), List.of(), false, "safety_rule");
        }
        // 2. kill switch and the control arm keep today's routing
        if (in.killSwitch()) {
            return new Decision(DecisionType.LEGACY, null, legacyTeam, List.of(), selectedIsPilot, "kill_switch");
        }
        if (in.arm() == Arm.CONTROL) {
            return new Decision(DecisionType.LEGACY, null, legacyTeam, List.of(), selectedIsPilot, "control_arm");
        }
        // 3. ml-service down or slow: the desk keeps working
        if (in.classification().isEmpty()) {
            return new Decision(DecisionType.LEGACY, null, legacyTeam, List.of(), selectedIsPilot, "ml_unavailable");
        }
        Classification c = in.classification().get();
        Intent top = tax.intent(c.intent());
        // 4. scope: by predicted intent or selected category
        boolean inPilot = top.pilot() || selectedIsPilot;
        if (!inPilot) {
            return new Decision(DecisionType.LEGACY, null, legacyTeam, List.of(), false, "out_of_scope");
        }
        // 5. mode of the pilot category (missing = LEGACY, the safe default)
        Mode mode = in.modes().getOrDefault(top.pilot() ? top.category() : selected, Mode.LEGACY);
        if (mode == Mode.LEGACY || mode == Mode.SHADOW) {
            return new Decision(DecisionType.LEGACY, null, legacyTeam, List.of(), true, "shadow");
        }
        // 6. confident and enough evidence; overrides can only raise the fitted threshold
        double threshold = Math.max(c.threshold(), in.thresholdOverrides().getOrDefault(top.key(), 0.0));
        boolean above = c.confidence() >= threshold && c.evidenceTokens() >= MIN_EVIDENCE_TOKENS;
        if (above) {
            return auto(top, mode, tax, "confident");
        }
        // 7. ask one question
        List<String> options = askOptions(c, tax);
        if (options.size() >= 2) {
            return new Decision(DecisionType.ASK, top.key(), null, options, true, "ambiguous");
        }
        if (options.size() == 1 && c.confidence() >= SINGLE_OPTION_CONFIDENCE) {
            return auto(top, mode, tax, "single_option");
        }
        // 8. a person routes it
        List<String> suggestions = c.top().stream().map(ScoredIntent::intent).filter(tax::hasIntent).toList();
        return new Decision(DecisionType.TRIAGE, null, tax.routing().triageTeam(), suggestions, true, "low_confidence");
    }

    private static Decision auto(Intent top, Mode mode, Taxonomy tax, String reason) {
        if (mode == Mode.ASSIST) {
            return new Decision(DecisionType.TRIAGE, top.key(), tax.routing().triageTeam(), List.of(top.key()), true, "assist");
        }
        return new Decision(DecisionType.AUTO, top.key(), top.team(), List.of(), true, reason);
    }

    /** Top entries with p >= 0.05 (max 3), plus pilot siblings of the top intent, deduplicated, max 4. */
    public static List<String> askOptions(Classification c, Taxonomy tax) {
        Set<String> options = new LinkedHashSet<>();
        c.top().stream().filter(s -> s.p() >= MIN_OPTION_P && tax.hasIntent(s.intent())).limit(MAX_MODEL_OPTIONS)
                .forEach(s -> options.add(s.intent()));
        options.addAll(tax.pilotSiblings(c.intent()));
        return options.stream().limit(MAX_OPTIONS).toList();
    }

    /** The employee answered the one question: their choice is the confirmed intent (confidence 1.0). */
    public Decision confirm(Decision ask, String confirmedIntent, Taxonomy tax) {
        if (ask.type() != DecisionType.ASK) {
            throw new IllegalStateException("Only an ASK decision can be confirmed, was " + ask.type());
        }
        if (!ask.options().contains(confirmedIntent)) {
            throw new IllegalArgumentException("confirmedIntent must be one of " + ask.options());
        }
        Intent chosen = tax.intent(confirmedIntent);
        return new Decision(DecisionType.DISAMBIGUATED, chosen.key(), chosen.team(), ask.options(), ask.inPilot(), "employee_choice");
    }
}
