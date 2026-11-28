package io.zerohop.triage.routing;

import java.util.List;

/**
 * Outcome of {@link DecisionPolicy}. {@code options} holds the question's choices for ASK and the model's suggestions
 * for TRIAGE; {@code intent} is the routed intent (AUTO/DISAMBIGUATED), the top guess (ASK) or the suggestion (ASSIST).
 */
public record Decision(DecisionType type, String intent, String team, List<String> options, boolean inPilot, String reason) {
    public Decision {
        options = options == null ? List.of() : List.copyOf(options);
    }
}
