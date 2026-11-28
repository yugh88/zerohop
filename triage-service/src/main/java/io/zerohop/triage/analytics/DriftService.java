package io.zerohop.triage.analytics;

import io.zerohop.triage.common.Json;
import io.zerohop.triage.ml.MlClient;
import io.zerohop.triage.ml.dto.ModelInfo;
import io.zerohop.triage.taxonomy.Intent;
import io.zerohop.triage.taxonomy.Taxonomy;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

/**
 * Drift monitor (doc 03 section 6): PSI of the last-7-day predicted-intent mix in the treatment arm against the
 * model's class priors (GET /v1/model). PSI above the alert level flags the category for review (ASSIST mode).
 */
@Service
public class DriftService {
    static final Duration WINDOW = Duration.ofDays(7);
    static final double EPSILON = 1e-4;

    public record Drift(Double psi, boolean flagged, double alertLevel, int n, Map<String, Double> actual, Map<String, Double> expected,
                        int windowDays, String modelVersion) {
    }

    private final JdbcTemplate jdbc;
    private final MlClient ml;
    private final Taxonomy taxonomy;
    private final KpiProperties props;
    private final Clock clock;

    public DriftService(JdbcTemplate jdbc, MlClient ml, Taxonomy taxonomy, KpiProperties props, Clock clock) {
        this.jdbc = jdbc;
        this.ml = ml;
        this.taxonomy = taxonomy;
        this.props = props;
        this.clock = clock;
    }

    public Drift current() {
        return compute(ml.model());
    }

    Drift compute(Optional<ModelInfo> model) {
        Instant since = clock.instant().minus(WINDOW);
        List<String> predicted = jdbc.query("select prediction from tickets where arm = 'treatment' and created_at >= ? and prediction is not null",
                (rs, i) -> rs.getString(1), OffsetDateTime.ofInstant(since, java.time.ZoneOffset.UTC)).stream()
                .map(Json::readMap).map(m -> m.get("intent")).filter(i -> i instanceof String).map(String.class::cast)
                .filter(taxonomy::hasIntent).toList();
        List<String> keys = taxonomy.intents().stream().map(Intent::key).toList();
        Map<String, Double> actual = new LinkedHashMap<>();
        keys.forEach(k -> actual.put(k, predicted.isEmpty() ? 0.0 : predicted.stream().filter(k::equals).count() / (double) predicted.size()));
        Map<String, Double> expected = model.map(ModelInfo::classPriors).orElse(Map.of());
        Double psi = expected.isEmpty() || predicted.isEmpty() ? null : Stats.psi(actual, expected, keys, EPSILON);
        return new Drift(psi, psi != null && psi > props.psiAlert(), props.psiAlert(), predicted.size(), actual, expected,
                (int) WINDOW.toDays(), model.map(ModelInfo::modelVersion).orElse(null));
    }
}
