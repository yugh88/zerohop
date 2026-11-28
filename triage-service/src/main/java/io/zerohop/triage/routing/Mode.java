package io.zerohop.triage.routing;

/** Routing mode per pilot category (doc 04). */
public enum Mode {
    /** Today's routing; nothing predicted (kill switch level). */
    LEGACY,
    /** Today's routing; prediction logged and scored. */
    SHADOW,
    /** Prediction shown to a triage agent, who confirms in one click. */
    ASSIST,
    /** Policy routes automatically; ask/triage below threshold. */
    AUTO
}
