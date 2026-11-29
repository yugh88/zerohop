package io.zerohop.triage.events;

import static io.zerohop.triage.support.TestData.TESSA;
import static org.assertj.core.api.Assertions.assertThat;

import io.zerohop.triage.support.Fixtures;
import io.zerohop.triage.support.ServiceTestBase;
import io.zerohop.triage.workflow.CreateTicketRequest;
import io.zerohop.triage.workflow.TicketService;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.TestPropertySource;

/** Scheduling is off here, so only the after-commit wake-up can publish the outbox rows. */
@TestPropertySource(properties = "zerohop.outbox.wake-on-commit=true")
class OutboxWakeIT extends ServiceTestBase {
    @Autowired
    TicketService tickets;

    @Test
    void outboxIsPublishedRightAfterCommitWithoutWaitingForAPoll() throws Exception {
        classifyAs(Fixtures.vpnConnectivity());
        tickets.create(person(TESSA), new CreateTicketRequest("AnyConnect stuck", null, null, Map.of("network", "Office"), null), null);
        long deadline = System.currentTimeMillis() + 3000;
        while (count("select count(*) from outbox where published_at is null") > 0 && System.currentTimeMillis() < deadline) {
            Thread.sleep(20);
        }
        assertThat(count("select count(*) from outbox where published_at is null")).isZero();
        assertThat(count("select count(*) from outbox")).isPositive();
    }
}
