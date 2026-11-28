package io.zerohop.triage.analytics;

import io.zerohop.triage.admin.AuditedSettingsService;
import io.zerohop.triage.ml.MlClient;
import io.zerohop.triage.ml.dto.ModelInfo;
import io.zerohop.triage.taxonomy.Intent;
import io.zerohop.triage.taxonomy.Taxonomy;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dashboard")
@PreAuthorize("hasAnyRole('admin', 'analyst')")
public class DashboardController {
    private final KpiService kpis;
    private final DriftService drift;
    private final MlClient ml;
    private final AuditedSettingsService settings;
    private final Taxonomy taxonomy;

    public DashboardController(KpiService kpis, DriftService drift, MlClient ml, AuditedSettingsService settings, Taxonomy taxonomy) {
        this.kpis = kpis;
        this.drift = drift;
        this.ml = ml;
        this.settings = settings;
        this.taxonomy = taxonomy;
    }

    @GetMapping("/summary")
    public KpiService.Summary summary(@RequestParam(required = false) String category,
                                      @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME) Instant from,
                                      @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME) Instant to) {
        return kpis.summary(category, from, to);
    }

    @GetMapping("/timeseries")
    public KpiService.Timeseries timeseries(@RequestParam(defaultValue = "resolution_hours") String metric,
                                            @RequestParam(required = false) String category) {
        return kpis.timeseries(metric, category);
    }

    @GetMapping("/model")
    public Map<String, Object> model(@RequestParam(required = false) String category) {
        Optional<ModelInfo> info = ml.model();
        Map<String, Object> out = new LinkedHashMap<>(kpis.routingHealth(category));
        out.put("drift", drift.compute(info));
        out.put("mlAvailable", info.isPresent() && ml.available());
        out.put("modelVersion", info.map(ModelInfo::modelVersion).orElse(null));
        out.put("evaluation", info.map(ModelInfo::evaluation).orElse(Map.of()));
        out.put("thresholds", thresholds(info, settings.current().thresholdOverrides(), taxonomy));
        return out;
    }

    @GetMapping("/routing")
    public KpiService.Routing routing(@RequestParam(required = false) String category) {
        return kpis.routing(category);
    }

    /** Fitted threshold per intent, the admin override (may only raise it) and the effective value the policy uses. */
    public static List<Map<String, Object>> thresholds(Optional<ModelInfo> info, Map<String, Double> overrides, Taxonomy taxonomy) {
        Map<String, Double> fitted = info.map(ModelInfo::thresholds).orElse(Map.of());
        return taxonomy.intents().stream().map((Intent i) -> {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("intent", i.key());
            m.put("label", i.label());
            m.put("pilot", i.pilot());
            Double f = fitted.get(i.key());
            Double o = overrides.get(i.key());
            m.put("fitted", f);
            m.put("override", o);
            Double effective = f == null ? o : (o == null ? f : Double.valueOf(Math.max(f, o)));
            m.put("effective", effective);
            return m;
        }).toList();
    }
}
