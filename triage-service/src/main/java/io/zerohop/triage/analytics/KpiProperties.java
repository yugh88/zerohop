package io.zerohop.triage.analytics;

import java.util.Map;
import org.springframework.boot.context.properties.ConfigurationProperties;

/** Doc 05 targets. Category keys come from taxonomy.json; values are configuration, not code. */
@ConfigurationProperties("zerohop.kpi")
public record KpiProperties(Map<String, Double> resolutionHoursTarget, double resolutionReductionTarget, double misrouteTarget,
                            double repeatTarget, double unresolvedMargin, double zeroHandoffTarget, double selfResolvedTarget,
                            double csatDeltaTarget, int openAgeHours, int bootstrapResamples, double psiAlert) {
    public KpiProperties {
        resolutionHoursTarget = resolutionHoursTarget == null ? Map.of() : Map.copyOf(resolutionHoursTarget);
    }
}
