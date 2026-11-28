package io.zerohop.triage.routing;

import java.util.Locale;

public enum DecisionType {
    AUTO, ASK, TRIAGE, LEGACY, RULE, DISAMBIGUATED;

    public String db() {
        return name().toLowerCase(Locale.ROOT);
    }
}
