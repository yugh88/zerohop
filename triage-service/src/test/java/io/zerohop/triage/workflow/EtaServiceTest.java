package io.zerohop.triage.workflow;

import static io.zerohop.triage.support.TestData.RAHUL;
import static io.zerohop.triage.support.TestData.TESSA;
import static org.assertj.core.api.Assertions.assertThat;

import io.zerohop.triage.support.Fixtures;
import io.zerohop.triage.support.ServiceTestBase;
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

class EtaServiceTest extends ServiceTestBase {
    @Autowired
    EtaService eta;
    @Autowired
    TicketService tickets;
    @Autowired
    TicketRepository repo;
    @Autowired
    io.zerohop.triage.intake.IntakeService intake;

    @Test
    void etaIsMonotonicInQueuePosition() {
        Instant now = Instant.parse("2026-11-28T09:00:00Z");
        Instant previous = null;
        for (int position = 0; position < 20; position++) {
            Instant at = EtaService.etaAt(now, position, 2.0, 0.5);
            if (previous != null) {
                assertThat(at).isAfter(previous);
            }
            previous = at;
        }
        assertThat(EtaService.etaAt(now, 4, 2.0, 0.5)).isEqualTo(now.plus(Duration.ofMinutes(150))); // 4/2 h + 0.5 h
    }

    @Test
    void noThroughputFallsBackToAPlainPromise() {
        assertThat(EtaService.etaAt(Instant.EPOCH, 3, 0, 1)).isNull();
        classifyAs(Fixtures.vpnConnectivity());
        TicketView t = tickets.create(person(TESSA), new CreateTicketRequest("AnyConnect stuck", null, null, Map.of("network", "Office"), null),
                null).ticket();
        assertThat(t.etaAt()).isNull();
        assertThat(t.etaText()).isEqualTo("within 1 working day");
    }

    @Test
    void withThroughputTheRequesterSeesAnExpectedTime() {
        // 14 network tickets resolved in the last 7 days -> 1/12 tickets per hour
        for (int i = 0; i < 14; i++) {
            Instant at = clock.instant().minus(Duration.ofDays(2));
            jdbc.update("insert into tickets(id, requester_id, text, selected_category, category, team, status, arm, routing_decision, "
                    + "created_at, updated_at, resolved_at) values (?,?,?,?,?,?,?,?,?,?,?,?)", 900 + i, TESSA, "x", "vpn_access", "vpn_access",
                    "network_ops", "closed", "treatment", "auto", Timestamp.from(at), Timestamp.from(at), Timestamp.from(at.plus(Duration.ofHours(1))));
        }
        classifyAs(Fixtures.vpnConnectivity());
        TicketView t = tickets.create(person(TESSA), new CreateTicketRequest("AnyConnect stuck", null, null, Map.of("network", "Office"), null),
                null).ticket();
        assertThat(t.etaAt()).isEqualTo(clock.instant().plus(Duration.ofHours(2))); // first in line + 2.0 h expected work
        // agents see SLA chips, not the employee ETA
        assertThat(tickets.get(t.id(), person(RAHUL)).etaAt()).isNull();
    }

    @Test
    void everyStatusChangeSendsOneNotificationWithTheEta() {
        classifyAs(Fixtures.vpnConnectivity());
        TicketView t = tickets.create(person(TESSA), new CreateTicketRequest("AnyConnect stuck", null, null, Map.of("network", "Office"), null),
                null).ticket();
        t = tickets.act(t.id(), "claim", new ActionRequest(t.version(), null, null, null, null, null, null, null, null), person(RAHUL));
        t = tickets.act(t.id(), "comment", new ActionRequest(t.version(), "on it", null, null, null, null, null, null, null), person(RAHUL));
        tickets.act(t.id(), "resolve", new ActionRequest(t.version(), null, null, null, null, null, null, "Fixed", null), person(RAHUL));
        assertThat(jdbc.queryForList("select data from ticket_events where ticket_id = ? and type = 'ticket_status_notified' order by id",
                String.class, t.id())).hasSize(3)
                .satisfies(list -> {
                    assertThat(list.get(0)).contains("\"status\":\"queued\"").contains("etaText");
                    assertThat(list.get(1)).contains("\"status\":\"in_progress\"").contains("etaAt");
                    assertThat(list.get(2)).contains("\"status\":\"resolved\"");
                });
        assertThat(count("select count(*) from outbox where aggregate_id = ? and type = 'ticket_status_notified'", t.id())).isEqualTo(3);
    }

    @Test
    void assetTagIsPrefilledFromEndpointInventory() {
        classifyAs(Fixtures.classification("laptop_hardware", 0.97, 0.89, 4));
        var r = intake.analyze(person(TESSA), new io.zerohop.triage.intake.AnalyzeRequest("battery swollen", null));
        assertThat(r.prefill()).containsKey("asset_tag");
        assertThat(r.prefill().get("asset_tag")).startsWith("ER-");
    }
}
