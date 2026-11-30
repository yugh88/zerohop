package io.zerohop.triage.seed;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import io.zerohop.triage.admin.AuditedSettingsService;
import io.zerohop.triage.analytics.DriftService;
import io.zerohop.triage.analytics.KpiService;
import io.zerohop.triage.ml.dto.ModelInfo;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import io.zerohop.triage.common.Json;
import io.zerohop.triage.ml.MlClient;
import io.zerohop.triage.support.TestClockConfig;
import java.io.InputStream;
import java.time.Instant;
import java.time.OffsetDateTime;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.core.io.ClassPathResource;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;

@SpringBootTest
@ActiveProfiles({"demo", "test"})
@TestPropertySource(properties = "zerohop.seed.enabled=true")
@Import(TestClockConfig.class)
class DemoSeederIT {
    @MockBean
    MlClient ml;
    @Autowired
    DemoDataSeeder seeder;
    @Autowired
    JdbcTemplate jdbc;
    @Autowired
    KpiService kpis;
    @Autowired
    AuditedSettingsService settings;

    @Autowired
    DriftService driftService;

    /** Same computation as ml-service GET /v1/model: confusion-matrix row totals, renormalised over pilot intents. */
    static Map<String, Double> pilotPriorsFromReport() throws Exception {
        JsonNode cm = Json.MAPPER.readTree(java.nio.file.Path.of("../ml-service/zerohop_ml/ml/artifacts/report.json").toFile())
                .get("confusion_matrix");
        var taxonomy = io.zerohop.triage.taxonomy.TaxonomyLoader.fromClasspath();
        Map<String, Double> rows = new java.util.HashMap<>();
        for (int i = 0; i < cm.get("labels").size(); i++) {
            double sum = 0;
            for (JsonNode v : cm.get("matrix").get(i)) {
                sum += v.asDouble();
            }
            rows.put(cm.get("labels").get(i).asText(), sum);
        }
        double total = taxonomy.intents().stream().filter(io.zerohop.triage.taxonomy.Intent::pilot)
                .mapToDouble(i -> rows.getOrDefault(i.key(), 0.0)).sum();
        Map<String, Double> out = new java.util.LinkedHashMap<>();
        taxonomy.intents().stream().filter(io.zerohop.triage.taxonomy.Intent::pilot)
                .forEach(i -> out.put(i.key(), rows.getOrDefault(i.key(), 0.0) / total));
        return out;
    }

    int count(String table) {
        Integer n = jdbc.queryForObject("select count(*) from " + table, Integer.class);
        return n == null ? 0 : n;
    }

    @Test
    void seedLoadsEverythingFastAndShowsTheTreatmentEffect() throws Exception {
        JsonNode file;
        try (InputStream in = new ClassPathResource("demo-seed.json").getInputStream()) {
            file = Json.MAPPER.readTree(in);
        }
        int events = 0;
        int approvals = 0;
        for (JsonNode t : file.get("tickets")) {
            events += t.get("events").size();
            approvals += t.get("approval") != null && !t.get("approval").isNull() ? 1 : 0;
        }
        // Loaded at startup by the ApplicationRunner
        assertThat(count("people")).isEqualTo(file.get("people").size());
        assertThat(count("tickets")).isEqualTo(file.get("tickets").size() + PersonaShowcase.TICKETS);
        assertThat(count("ticket_events")).isEqualTo(events + PersonaShowcase.EVENTS);
        assertThat(count("approvals")).isEqualTo(approvals + PersonaShowcase.APPROVALS);
        assertThat(jdbc.queryForObject("select count(*) from tickets where seeded = false", Integer.class)).isZero();
        assertThat(settings.current().pilotStart()).isEqualTo(OffsetDateTime.parse(file.get("pilotStart").asText()).toInstant());
        assertThat(settings.current().modes()).containsValue(io.zerohop.triage.routing.Mode.AUTO);

        // Treatment beats control on mean resolution time in both pilot categories
        for (String category : new String[]{"vpn_access", "laptop_performance"}) {
            KpiService.Kpi m1 = kpis.summary(category, null, null).kpis().get(0);
            assertThat(m1.key()).isEqualTo("M1");
            assertThat(m1.treatment()).as(category).isLessThan(m1.control());
            assertThat(m1.ciHigh()).as(category + " CI excludes 0").isLessThan(0.0);
        }

        // Drift measured like with like is quiet on healthy data: pilot priors from the committed model report
        Map<String, Double> pilotPriors = pilotPriorsFromReport();
        DriftService.Drift drift = driftService.compute(Optional.of(new ModelInfo("m", List.of(), Map.of(), null, null, null, Map.of(),
                pilotPriors, Map.of())));
        assertThat(drift.psi()).as("PSI vs training").isLessThan(0.2);
        assertThat(drift.psiReference()).as("PSI vs weeks 1-2").isLessThan(0.2);
        assertThat(drift.flagged()).isFalse();

        // New tickets get ids after the seeded ones
        Long maxSeeded = jdbc.queryForObject("select max(id) from tickets", Long.class);
        jdbc.update("insert into tickets(requester_id, text, selected_category, category, team, status, arm, routing_decision, created_at, "
                + "updated_at) values ('u-emp-6', 'x', 'vpn_access', 'vpn_access', 'network_ops', 'queued', 'treatment', 'auto', ?, ?)",
                java.sql.Timestamp.from(Instant.now()), java.sql.Timestamp.from(Instant.now()));
        assertThat(jdbc.queryForObject("select max(id) from tickets", Long.class)).isEqualTo(maxSeeded + 1);

        // Re-seeding an empty database takes well under the 15 s budget
        for (String table : new String[]{"outbox", "reroute_feedback", "approval_action_tokens", "approvals", "ticket_events", "analyses",
                "tickets", "settings_audit", "settings"}) {
            jdbc.update("delete from " + table);
        }
        jdbc.update("update people set manager_id = null");
        jdbc.update("delete from people");
        DemoDataSeeder.SeedResult r = seeder.seed();
        assertThat(r.millis()).isLessThan(15_000);
        assertThat(r.tickets()).isEqualTo(file.get("tickets").size() + PersonaShowcase.TICKETS);
    }
}
