package io.zerohop.triage.analytics;

import java.util.Map;
import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * Doc 05 committed targets (treatment arm). Category keys come from taxonomy.json; values are configuration, not code.
 * M1 has two lines per category: all tickets, and tickets handled by people (self-fixes excluded).
 */
@ConfigurationProperties("zerohop.kpi")
public record KpiProperties(Map<String, Double> resolutionHoursTarget, Map<String, Double> resolutionHoursPeopleTarget,
                            Map<String, Double> misrouteTarget, double repeatTarget, double unresolvedMargin,
                            double firstResponseReductionTarget, double selfResolvedTarget, double csatDeltaTarget, int openAgeHours,
                            int bootstrapResamples, double psiAlert) {
    public KpiProperties {
        resolutionHoursTarget = resolutionHoursTarget == null ? Map.of() : Map.copyOf(resolutionHoursTarget);
        resolutionHoursPeopleTarget = resolutionHoursPeopleTarget == null ? Map.of() : Map.copyOf(resolutionHoursPeopleTarget);
        misrouteTarget = misrouteTarget == null ? Map.of() : Map.copyOf(misrouteTarget);
    }
}
