package io.zerohop.triage.events;

import static io.zerohop.triage.support.TestData.TESSA;
import static org.assertj.core.api.Assertions.assertThat;

import io.zerohop.triage.support.Fixtures;
import io.zerohop.triage.support.ServiceTestBase;
import io.zerohop.triage.workflow.CreateTicketRequest;
import io.zerohop.triage.workflow.TicketService;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;

@RecordApplicationEvents
class OutboxRelayIT extends ServiceTestBase {
    @Autowired
    OutboxRelay relay;
    @Autowired
    TicketService tickets;
    @Autowired
    DomainEventPublisher publisher;
    @Autowired
    ApplicationEvents applicationEvents;

    @Test
    void unpublishedRowsArePublishedOnceInOrderAndMarked() {
        classifyAs(Fixtures.vpnConnectivity());
        long id = tickets.create(person(TESSA), new CreateTicketRequest("AnyConnect stuck", null, null, Map.of("network", "Office"), null), null)
                .ticket().id();
        int rows = count("select count(*) from outbox where published_at is null");
        assertThat(rows).isGreaterThan(0);
        assertThat(publisher.kafkaEnabled()).isFalse();

        assertThat(relay.relayOnce()).isEqualTo(rows);
        assertThat(count("select count(*) from outbox where published_at is null")).isZero();
        assertThat(count("select count(*) from outbox where attempts = 1")).isEqualTo(rows);

        List<TicketEventPublished> received = applicationEvents.stream(TicketEventPublished.class).toList();
        assertThat(received).hasSize(rows).allSatisfy(e -> assertThat(e.ticketId()).isEqualTo(id));
        List<String> ids = jdbc.queryForList("select event_id from outbox order by id", String.class);
        assertThat(received).extracting(TicketEventPublished::eventId).containsExactlyElementsOf(ids);
        assertThat(received.get(0).payload()).contains("\"type\":\"created\"").contains("\"ref\":\"ZH-");

        // second run publishes nothing: exactly once per row from the relay's side
        assertThat(relay.relayOnce()).isZero();
        assertThat(applicationEvents.stream(TicketEventPublished.class)).hasSize(rows);
    }

    @Test
    void relayRunsWithNothingToDo() {
        assertThat(relay.relayOnce()).isZero();
        assertThat(relay.lagSeconds()).isZero();
    }

    @Test
    void lagIsTheAgeOfTheOldestUnpublishedEvent() {
        classifyAs(Fixtures.vpnConnectivity());
        tickets.create(person(TESSA), new CreateTicketRequest("AnyConnect stuck", null, null, Map.of("network", "Office"), null), null);
        clock.advance(java.time.Duration.ofSeconds(90));
        assertThat(relay.lagSeconds()).isBetween(89.0, 91.0);
        assertThat(relay.selectSql()).doesNotContain("skip locked"); // H2; PostgreSQL adds FOR UPDATE SKIP LOCKED
    }
}
