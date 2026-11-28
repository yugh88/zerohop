package io.zerohop.triage.routing;

import java.util.Locale;

/** A/B arm. Randomised by employee (doc 05). */
public enum Arm {
    TREATMENT, CONTROL;

    public String db() {
        return name().toLowerCase(Locale.ROOT);
    }

    public static Arm fromDb(String value) {
        return valueOf(value.toUpperCase(Locale.ROOT));
    }
}
