package io.zerohop.triage.analytics;

import static io.zerohop.triage.support.TestData.ANANYA;
import static io.zerohop.triage.support.TestData.LARS;
import static io.zerohop.triage.support.TestData.TESSA;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.assertj.core.api.Assertions.within;

import io.zerohop.triage.admin.AuditedSettingsService;
import io.zerohop.triage.common.ApiException;
import io.zerohop.triage.support.ServiceTestBase;
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

class KpiServiceTest extends ServiceTestBase {
    @Autowired
    KpiService kpis;
    @Autowired
    AuditedSettingsService settings;

    Instant pilotStart;
    long nextId = 1;

    @BeforeEach
    void pilotStartsTwoWeeksAgo() {
        pilotStart = clock.instant().minus(Duration.ofDays(14));
        settings.put(AuditedSettingsService.PILOT_START, pilotStart, "test");
    }

    /** Inserts a ticket created {@code daysAfterStart} days after pilot start, resolved after {@code hours} (null = open). */
    long ticket(String requester, String arm, String selected, String category, String intent, double daysAfterStart, Double hours,
                int reroutes, int reopens, Integer csat, String status) {
        Instant created = pilotStart.plus(Duration.ofMinutes((long) (daysAfterStart * 24 * 60)));
        Instant resolved = hours == null ? null : created.plus(Duration.ofMinutes((long) (hours * 60)));
        long id = nextId++;
        jdbc.update("insert into tickets(id, requester_id, text, selected_category, intent, category, team, status, arm, routing_decision, "
                        + "reroute_count, reopen_count, csat, created_at, updated_at, resolved_at) values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                id, requester, "t", selected, intent, category, "network_ops", status, arm, arm.equals("treatment") ? "auto" : "legacy",
                reroutes, reopens, csat, Timestamp.from(created), Timestamp.from(created), resolved == null ? null : Timestamp.from(resolved));
        return id;
    }

    KpiService.Kpi kpi(KpiService.Summary s, String key) {
        return s.kpis().stream().filter(k -> k.key().equals(key)).findFirst().orElseThrow();
    }

    @Test
    void m1MeanResolutionByArmAndPeriod() {
        ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_connectivity", 1, 4.0, 0, 0, 5, "closed");
        ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_mfa", 9, 6.0, 0, 0, 4, "closed");
        ticket(LARS, "control", "vpn_access", "vpn_access", "vpn_connectivity", 2, 20.0, 1, 0, 3, "closed");
        ticket(LARS, "control", "vpn_access", "vpn_access", "vpn_mfa", 10, 30.0, 0, 0, 2, "closed");
        ticket(LARS, "control", "vpn_access", "vpn_access", "vpn_mfa", -3, 40.0, 1, 0, null, "closed"); // baseline
        KpiService.Summary s = kpis.summary("vpn_access", null, null);
        KpiService.Kpi m1 = kpi(s, "M1");
        assertThat(m1.treatment()).isCloseTo(5.0, within(0.01));
        assertThat(m1.control()).isCloseTo(25.0, within(0.01));
        assertThat(m1.baseline()).isCloseTo(40.0, within(0.01));
        assertThat(m1.difference()).isCloseTo(-20.0, within(0.01));
        assertThat(m1.nTreatment()).isEqualTo(2);
        assertThat(s.groups().get("baseline").tickets()).isEqualTo(1);
        assertThat(s.simulated()).isTrue();
        KpiService.Kpi m6 = kpi(s, "M6");
        assertThat(m6.treatment()).isCloseTo(4.5, within(1e-9));
        assertThat(m6.control()).isCloseTo(2.5, within(1e-9));
    }

    /** Appends a ticket event {@code hoursAfterCreate} after the ticket was created. */
    void event(long ticketId, String actor, String type, double hoursAfterCreate) {
        Instant created = jdbc.queryForObject("select created_at from tickets where id = ?", java.time.OffsetDateTime.class, ticketId)
                .toInstant();
        jdbc.update("insert into ticket_events(ticket_id, at, actor_id, type, data) values (?,?,?,?,?)", ticketId,
                Timestamp.from(created.plus(Duration.ofMinutes((long) (hoursAfterCreate * 60)))), actor, type, "{}");
    }

    @Test
    void m1PeopleHandledLineExcludesSelfFixesAndBothLinesDecideTheStatus() {
        ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_connectivity", 1, 0.5, 0, 0, null, "self_resolved");
        ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_connectivity", 2, 11.5, 0, 0, null, "closed");
        ticket(LARS, "control", "vpn_access", "vpn_access", "vpn_connectivity", 1, 20.0, 0, 0, null, "closed");
        KpiService.Kpi m1 = kpi(kpis.summary("vpn_access", null, null), "M1");
        assertThat(m1.treatment()).isCloseTo(6.0, within(0.01));                       // all tickets, self-fix included
        assertThat((Double) m1.secondary().get("peopleTreatment")).isCloseTo(11.5, within(0.01));
        assertThat(m1.secondary()).containsEntry("peopleTarget", 12.0);
        assertThat(m1.targetText()).isEqualTo("≤ 11 h; handled by people ≤ 12 h");
        assertThat(m1.status()).isEqualTo("on_target");

        ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_mfa", 3, 13.0, 0, 0, null, "closed"); // people mean 12.25 h
        KpiService.Kpi worse = kpi(kpis.summary("vpn_access", null, null), "M1");
        assertThat(worse.treatment()).isCloseTo(25.0 / 3, within(0.01));                // still ≤ 11 h over all tickets
        assertThat(worse.status()).isEqualTo("not_yet");                                 // but the people-handled line is missed
    }

    @Test
    void m2HasATargetPerCategoryAndBothNeedsEachCategoryToMeetItsOwn() {
        for (int i = 0; i < 10; i++) {
            ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_connectivity", 1 + i * 0.1, 4.0, i == 0 ? 1 : 0, 0, null, "closed");
            ticket(TESSA, "treatment", "laptop_performance", "laptop_performance", "laptop_slow", 1 + i * 0.1, 4.0, i == 0 ? 1 : 0, 0, null,
                    "closed");
        }
        KpiService.Kpi vpn = kpi(kpis.summary("vpn_access", null, null), "M2");
        KpiService.Kpi laptop = kpi(kpis.summary("laptop_performance", null, null), "M2");
        KpiService.Kpi both = kpi(kpis.summary(null, null, null), "M2");
        assertThat(vpn.treatment()).isCloseTo(0.10, within(1e-9));
        assertThat(vpn.target()).isEqualTo(0.12);
        assertThat(vpn.status()).isEqualTo("on_target");                                 // 10% ≤ 12%
        assertThat(laptop.target()).isEqualTo(0.09);
        assertThat(laptop.status()).isEqualTo("not_yet");                                // 10% > 9%
        assertThat(both.status()).isEqualTo("not_yet");
        assertThat(both.target()).isNull();
        assertThat(both.targetText()).contains("≤ 12%").contains("≤ 9%");
        assertThat(kpis.timeseries("misroute_rate", "laptop_performance").target()).isEqualTo(0.09);
    }

    @Test
    void m5IsTheSelfFixShareWithFirstUsefulResponseOnlyFromSupportAnalystActions() {
        long fixed = ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_connectivity", 1, 0.5, 0, 0, null, "self_resolved");
        long worked = ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_connectivity", 2, 6.0, 0, 0, null, "closed");
        long control = ticket(LARS, "control", "vpn_access", "vpn_access", "vpn_connectivity", 1, 20.0, 1, 0, null, "closed");
        event(worked, "system", "rerouted", 0.2);                                       // a reassignment is not a response
        event(worked, ANANYA, "commented", 0.4);                                         // nor is the employee's own comment
        event(control, "u-agent-net", "rerouted", 1.0);

        KpiService.Kpi none = kpi(kpis.summary("vpn_access", null, null), "M5");
        assertThat(none.label()).isEqualTo("First useful response · self-fix");
        assertThat(none.treatment()).isCloseTo(0.5, within(1e-9));                      // 1 of 2 resolved tickets self-fixed
        assertThat(none.target()).isEqualTo(0.12);                                       // v1.3 committed self-fix share (application.yml)
        assertThat(none.secondary()).containsEntry("firstResponseMeasured", false);
        assertThat(none.targetText()).contains("measured from week 1");
        assertThat(none.status()).isEqualTo("not_yet");                                 // half the measure is not measured yet

        event(worked, "u-agent-net", "claimed", 1.0);
        event(control, "u-agent-net", "claimed", 8.0);
        KpiService.Kpi m5 = kpi(kpis.summary("vpn_access", null, null), "M5");
        assertThat(m5.secondary()).containsEntry("firstResponseMeasured", true);
        assertThat((Double) m5.secondary().get("firstResponseTreatment")).isCloseTo(0.75, within(0.01)); // self-fix 0.5 h, claim 1.0 h
        assertThat((Double) m5.secondary().get("firstResponseControl")).isCloseTo(8.0, within(0.01));
        assertThat(m5.status()).isEqualTo("on_target");                                 // ≥ 12% self-fix and ≥ 30% faster first response
        assertThat(fixed).isPositive();
    }

    @Test
    void m2MisroutingAndM5SelfFixShare() {
        ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_connectivity", 1, 4.0, 0, 0, null, "closed");
        ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_connectivity", 2, 4.0, 0, 0, null, "self_resolved");
        ticket(LARS, "control", "vpn_access", "vpn_access", "vpn_connectivity", 1, 20.0, 1, 0, null, "closed");
        ticket(LARS, "control", "vpn_access", "vpn_access", "vpn_connectivity", 2, 20.0, 0, 0, null, "closed");
        KpiService.Summary s = kpis.summary("vpn_access", null, null);
        assertThat(kpi(s, "M2").treatment()).isEqualTo(0.0);
        assertThat(kpi(s, "M2").control()).isEqualTo(0.5);
        assertThat(kpi(s, "M2").status()).isEqualTo("on_target");
        assertThat(kpi(s, "M5").treatment()).isEqualTo(0.5);
        assertThat(kpi(s, "M5").control()).isEqualTo(0.0);
    }

    @Test
    void m3RepeatIsReopenedOrSameEmployeeSameIntentWithinSevenDays() {
        ticket(TESSA, "treatment", "vpn_access", "vpn_access", "vpn_connectivity", 1, 2.0, 0, 0, null, "closed");
        ticket(TESSA, "treatment", "vpn_access", "vpn_access", "vpn_connectivity", 5, 2.0, 0, 0, null, "closed");  // repeat (4 days)
        ticket(TESSA, "treatment", "vpn_access", "vpn_access", "vpn_connectivity", 13, 2.0, 0, 0, null, "closed"); // 8 days later: new
        ticket(TESSA, "treatment", "vpn_access", "vpn_access", "vpn_mfa", 13.5, 2.0, 0, 1, null, "closed");          // reopened
        KpiService.Summary s = kpis.summary("vpn_access", null, null);
        assertThat(kpi(s, "M3").treatment()).isCloseTo(0.5, within(1e-9));
    }

    @Test
    void m4CountsOpenTicketsOlderThan48HoursAndIsANonInferiorityCheck() {
        ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_connectivity", 13.9, null, 0, 0, null, "queued"); // 2.4 h old
        ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_connectivity", 10, null, 0, 0, null, "in_progress"); // 4 days old
        ticket(LARS, "control", "vpn_access", "vpn_access", "vpn_connectivity", 10, null, 0, 0, null, "queued");
        ticket(LARS, "control", "vpn_access", "vpn_access", "vpn_connectivity", 11, 3.0, 0, 0, null, "closed");
        KpiService.Kpi m4 = kpi(kpis.summary(null, null, null), "M4");
        assertThat(m4.treatment()).isCloseTo(0.5, within(1e-9));
        assertThat(m4.control()).isCloseTo(0.5, within(1e-9));
        assertThat(m4.secondary()).containsEntry("openOver48hTreatment", 1L);
        assertThat(m4.target()).isEqualTo(0.02);
    }

    @Test
    void m4ShowsTheRateItIsJudgedOnOpenOver48HoursOrReopened() {
        ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_connectivity", 10, null, 0, 0, null, "in_progress"); // 4 days old
        ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_connectivity", 11, 3.0, 0, 1, null, "closed");      // reopened
        ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_connectivity", 11, 3.0, 0, 0, null, "closed");
        ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_connectivity", 11, 3.0, 0, 0, null, "closed");
        ticket(LARS, "control", "vpn_access", "vpn_access", "vpn_connectivity", 11, 3.0, 0, 1, null, "closed");          // reopened
        ticket(LARS, "control", "vpn_access", "vpn_access", "vpn_connectivity", 11, 3.0, 0, 0, null, "closed");
        KpiService.Kpi m4 = kpi(kpis.summary(null, null, null), "M4");
        assertThat(m4.treatment()).isCloseTo(0.5, within(1e-9));
        assertThat(m4.control()).isCloseTo(0.5, within(1e-9));
        assertThat(m4.secondary()).containsEntry("openOver48hTreatment", 1L);
    }

    @Test
    void populationIsByIntentCategoryOrSelectedCategory() {
        ticket(ANANYA, "treatment", "other_unclear", "vpn_access", "vpn_connectivity", 1, 2.0, 0, 0, null, "closed"); // in (intent)
        ticket(ANANYA, "treatment", "vpn_access", "password_reset", "password_reset", 1, 2.0, 0, 0, null, "closed"); // in (selected)
        ticket(ANANYA, "treatment", "email_issue", "email_issue", "email_issue", 1, 2.0, 0, 0, null, "closed");         // out
        assertThat(kpis.summary(null, null, null).groups().get("treatment").tickets()).isEqualTo(2);
        assertThat(kpis.summary("vpn_access", null, null).groups().get("treatment").tickets()).isEqualTo(2);
        assertThat(kpis.summary("laptop_performance", null, null).groups().get("treatment").tickets()).isZero();
    }

    @Test
    void timeseriesHasBaselineWeeksBeforeAndPilotWeeksAfterStart() {
        ticket(LARS, "control", "vpn_access", "vpn_access", "vpn_mfa", -10, 30.0, 0, 0, null, "closed"); // week -2
        ticket(LARS, "control", "vpn_access", "vpn_access", "vpn_mfa", 1, 20.0, 0, 0, null, "closed");   // week 1
        ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_mfa", 8, 6.0, 0, 0, null, "closed"); // week 2
        KpiService.Timeseries ts = kpis.timeseries("resolution_hours", "vpn_access");
        assertThat(ts.target()).isEqualTo(11.0);
        Map<String, KpiService.Series> byKey = new java.util.HashMap<>();
        ts.series().forEach(s -> byKey.put(s.key(), s));
        assertThat(byKey.get("baseline").points()).singleElement().satisfies(p -> assertThat(p.week()).isEqualTo(-2));
        assertThat(byKey.get("control").points()).singleElement().satisfies(p -> assertThat(p.week()).isEqualTo(1));
        assertThat(byKey.get("treatment").points()).singleElement().satisfies(p -> {
            assertThat(p.week()).isEqualTo(2);
            assertThat(p.value()).isCloseTo(6.0, within(0.01));
        });
        assertThatThrownBy(() -> kpis.timeseries("vibes", null)).isInstanceOf(ApiException.class);
    }

    @Test
    void timeseriesLeavesOutThePilotWeekThatIsStillInProgress() {
        // Found in the live demo: today's tickets formed a partial "W7" that dropped the treatment line to 0 h.
        pilotStart = clock.instant().minus(Duration.ofDays(10));
        settings.put(AuditedSettingsService.PILOT_START, pilotStart, "test");
        ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_mfa", 2, 6.0, 0, 0, null, "closed");  // week 1, complete
        ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_mfa", 8, 0.1, 0, 0, null, "closed");  // week 2, in progress
        KpiService.Timeseries ts = kpis.timeseries("resolution_hours", "vpn_access");
        KpiService.Series treatment = ts.series().stream().filter(s -> s.key().equals("treatment")).findFirst().orElseThrow();
        assertThat(treatment.points()).extracting(KpiService.Point::week).containsExactly(1);
    }

    @Test
    void unknownCategoryIsRejected() {
        assertThatThrownBy(() -> kpis.summary("email_issue", null, null)).isInstanceOf(ApiException.class);
    }

    @Test
    void routingHealthReportsDecisionMixAndPrecisionProxy() {
        ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_connectivity", 1, 2.0, 0, 0, null, "closed");
        ticket(ANANYA, "treatment", "vpn_access", "vpn_access", "vpn_connectivity", 2, 2.0, 1, 0, null, "closed");
        Map<String, Object> h = kpis.routingHealth(null);
        assertThat(h.get("coverage")).isEqualTo(1.0);
        assertThat(h.get("precisionProxy")).isEqualTo(0.5);
    }
}
