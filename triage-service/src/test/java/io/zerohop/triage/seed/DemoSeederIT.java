package io.zerohop.triage.seed;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import io.zerohop.triage.admin.AuditedSettingsService;
import io.zerohop.triage.analytics.KpiService;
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
        assertThat(count("tickets")).isEqualTo(file.get("tickets").size());
        assertThat(count("ticket_events")).isEqualTo(events);
        assertThat(count("approvals")).isEqualTo(approvals);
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

        // New tickets get ids after the seeded ones
        Long maxSeeded = jdbc.queryForObject("select max(id) from tickets", Long.class);
        jdbc.update("insert into tickets(requester_id, text, selected_category, category, team, status, arm, routing_decision, created_at, "
                + "updated_at) values ('u-emp-6', 'x', 'vpn_access', 'vpn_access', 'network_ops', 'queued', 'treatment', 'auto', ?, ?)",
                java.sql.Timestamp.from(Instant.now()), java.sql.Timestamp.from(Instant.now()));
        assertThat(jdbc.queryForObject("select max(id) from tickets", Long.class)).isEqualTo(maxSeeded + 1);

        // Re-seeding an empty database takes well under the 15 s budget
        for (String table : new String[]{"outbox", "reroute_feedback", "approvals", "ticket_events", "analyses", "tickets", "settings_audit",
                "settings"}) {
            jdbc.update("delete from " + table);
        }
        jdbc.update("update people set manager_id = null");
        jdbc.update("delete from people");
        DemoDataSeeder.SeedResult r = seeder.seed();
        assertThat(r.millis()).isLessThan(15_000);
        assertThat(r.tickets()).isEqualTo(file.get("tickets").size());
    }
}
