package io.zerohop.triage.workflow;

import java.time.Duration;

/** Response targets by priority: 1 -> 4 h, 2 -> 8 h, 3 -> 24 h, 4 -> 72 h. */
public final class SlaPolicy {
    private SlaPolicy() {
    }

    public static Duration target(int priority) {
        return switch (priority) {
            case 1 -> Duration.ofHours(4);
            case 2 -> Duration.ofHours(8);
            case 3 -> Duration.ofHours(24);
            default -> Duration.ofHours(72);
        };
    }
}
