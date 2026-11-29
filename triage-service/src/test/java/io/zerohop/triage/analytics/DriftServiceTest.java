package io.zerohop.triage.analytics;

import static io.zerohop.triage.support.TestData.ANANYA;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

import io.zerohop.triage.admin.AuditedSettingsService;
import io.zerohop.triage.ml.dto.ModelInfo;
import io.zerohop.triage.support.ServiceTestBase;
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

class DriftServiceTest extends ServiceTestBase {
    @Autowired
    DriftService drift;
    @Autowired
    AuditedSettingsService settings;

    static final Map<String, Double> PRIORS = Map.of("vpn_new_access", 0.3, "vpn_connectivity", 0.2, "vpn_mfa", 0.05, "laptop_slow", 0.3,
            "laptop_hardware", 0.1, "laptop_disk", 0.05);
    long id = 1;
    Instant pilotStart;

    @BeforeEach
    void start() {
        pilotStart = clock.instant().minus(Duration.ofDays(35));
        settings.put(AuditedSettingsService.PILOT_START, pilotStart, "test");
    }

    void tickets(Instant at, Map<String, Integer> counts) {
        counts.forEach((intent, n) -> {
            for (int i = 0; i < n; i++) {
                jdbc.update("insert into tickets(id, requester_id, text, selected_category, category, team, status, arm, routing_decision, "
                        + "prediction, created_at, updated_at) values (?,?,?,?,?,?,?,?,?,?,?,?)", id++, ANANYA, "t", "vpn_access", "vpn_access",
                        "network_ops", "closed", "treatment", "auto", "{\"intent\":\"" + intent + "\"}", Timestamp.from(at), Timestamp.from(at));
            }
        });
    }

    static Map<String, Integer> asCounts(Map<String, Double> mix, int total) {
        return mix.entrySet().stream().collect(java.util.stream.Collectors.toMap(Map.Entry::getKey, e -> (int) Math.round(e.getValue() * total)));
    }

    Optional<ModelInfo> model() {
        return Optional.of(new ModelInfo("m", List.of(), Map.of(), null, null, null, Map.of(), PRIORS, Map.of()));
    }

    @Test
    void identicalMixesGiveZeroAndNoFlag() {
        tickets(pilotStart.plus(Duration.ofDays(3)), asCounts(PRIORS, 200));
        tickets(clock.instant().minus(Duration.ofDays(2)), asCounts(PRIORS, 200));
        DriftService.Drift d = drift.compute(model());
        assertThat(d.psi()).isCloseTo(0.0, within(1e-6));
        assertThat(d.psiReference()).isCloseTo(0.0, within(1e-6));
        assertThat(d.flagged()).isFalse();
        assertThat(d.n()).isEqualTo(200);
        assertThat(d.nReference()).isEqualTo(200);
    }

    @Test
    void aShiftedMixIsFlaggedAgainstBothReferences() {
        tickets(pilotStart.plus(Duration.ofDays(3)), asCounts(PRIORS, 200));
        tickets(clock.instant().minus(Duration.ofDays(2)), Map.of("vpn_mfa", 120, "laptop_disk", 60, "laptop_slow", 20));
        DriftService.Drift d = drift.compute(model());
        assertThat(d.psi()).isGreaterThan(0.2);
        assertThat(d.psiReference()).isGreaterThan(0.2);
        assertThat(d.flagged()).isTrue();
    }

    @Test
    void nonPilotPredictionsAreLeftOutAndTheMixRenormalised() {
        tickets(clock.instant().minus(Duration.ofDays(2)), asCounts(PRIORS, 100));
        tickets(clock.instant().minus(Duration.ofDays(2)), Map.of("email_issue", 500, "password_reset", 300));
        DriftService.Drift d = drift.compute(model());
        assertThat(d.n()).isEqualTo(100);
        assertThat(d.psi()).isCloseTo(0.0, within(1e-6));
        assertThat(d.actual().values().stream().mapToDouble(Double::doubleValue).sum()).isCloseTo(1.0, within(1e-9));
    }

    @Test
    void withoutTheModelOnlyTheReferenceWindowIsUsed() {
        tickets(pilotStart.plus(Duration.ofDays(3)), asCounts(PRIORS, 100));
        tickets(clock.instant().minus(Duration.ofDays(2)), asCounts(PRIORS, 100));
        DriftService.Drift d = drift.compute(Optional.empty());
        assertThat(d.psi()).isNull();
        assertThat(d.psiReference()).isNotNull();
    }
}
