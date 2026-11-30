package io.zerohop.triage.analytics;

import io.zerohop.triage.admin.AuditedSettingsService;
import io.zerohop.triage.common.Json;
import io.zerohop.triage.ml.MlClient;
import io.zerohop.triage.ml.dto.ModelInfo;
import io.zerohop.triage.taxonomy.Intent;
import io.zerohop.triage.taxonomy.Taxonomy;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

/**
 * Drift monitor (doc 03 section 6), measured like with like: the predicted mix of pilot intents (renormalised) in the
 * treatment arm over the last 7 days, compared (a) with the model's pilot-scope training priors and (b) with the first
 * 14 days of the pilot (reference window, same population). Flagged when either PSI exceeds the alert level.
 */
@Service
public class DriftService {
    static final Duration WINDOW = Duration.ofDays(7);
    static final Duration REFERENCE = Duration.ofDays(14);
    static final double EPSILON = 1e-4;

    public record Drift(Double psi, Double psiReference, boolean flagged, double alertLevel, int n, int nReference,
                        Map<String, Double> actual, Map<String, Double> expected, Map<String, Double> reference, int windowDays,
                        String modelVersion) {
    }

    private final JdbcTemplate jdbc;
    private final MlClient ml;
    private final Taxonomy taxonomy;
    private final KpiProperties props;
    private final AuditedSettingsService settings;
    private final Clock clock;

    public DriftService(JdbcTemplate jdbc, MlClient ml, Taxonomy taxonomy, KpiProperties props, AuditedSettingsService settings,
                        Clock clock) {
        this.jdbc = jdbc;
        this.ml = ml;
        this.taxonomy = taxonomy;
        this.props = props;
        this.settings = settings;
        this.clock = clock;
    }

    /** Cached with the other KPIs (60 s, evicted by ticket events): reads a week of predictions. */
    @org.springframework.cache.annotation.Cacheable(cacheNames = KpiCacheEvictor.CACHE, key = "'drift'")
    public Drift current() {
        return compute(ml.model());
    }

    public Drift compute(Optional<ModelInfo> model) {
        List<String> keys = taxonomy.intents().stream().filter(Intent::pilot).map(Intent::key).toList();
        Instant now = clock.instant();
        List<String> recent = predicted(now.minus(WINDOW), now, keys);
        Instant pilotStart = settings.current().pilotStart();
        List<String> early = pilotStart == null ? List.of() : predicted(pilotStart, pilotStart.plus(REFERENCE), keys);
        Map<String, Double> actual = mix(recent, keys);
        Map<String, Double> reference = mix(early, keys);
        Map<String, Double> expected = model.map(ModelInfo::pilotPriors).orElse(Map.of());
        Double psi = expected.isEmpty() || recent.isEmpty() ? null : Stats.psi(actual, expected, keys, EPSILON);
        Double psiRef = early.isEmpty() || recent.isEmpty() ? null : Stats.psi(actual, reference, keys, EPSILON);
        boolean flagged = (psi != null && psi > props.psiAlert()) || (psiRef != null && psiRef > props.psiAlert());
        return new Drift(psi, psiRef, flagged, props.psiAlert(), recent.size(), early.size(), actual, expected, reference,
                (int) WINDOW.toDays(), model.map(ModelInfo::modelVersion).orElse(null));
    }

    /** Predicted pilot intents of treatment tickets created in [from, to). */
    private List<String> predicted(Instant from, Instant to, List<String> keys) {
        return jdbc.query("select prediction from tickets where arm = 'treatment' and showcase = false and created_at >= ? and created_at < ? "
                        + "and prediction is not null", (rs, i) -> rs.getString(1),
                        OffsetDateTime.ofInstant(from, ZoneOffset.UTC), OffsetDateTime.ofInstant(to, ZoneOffset.UTC)).stream()
                .map(Json::readMap).map(m -> m.get("intent")).filter(i -> i instanceof String).map(String.class::cast)
                .filter(keys::contains).toList();
    }

    private static Map<String, Double> mix(List<String> values, List<String> keys) {
        Map<String, Double> m = new LinkedHashMap<>();
        keys.forEach(k -> m.put(k, values.isEmpty() ? 0.0 : values.stream().filter(k::equals).count() / (double) values.size()));
        return m;
    }
}
