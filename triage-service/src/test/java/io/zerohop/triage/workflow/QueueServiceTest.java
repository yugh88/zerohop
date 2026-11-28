package io.zerohop.triage.workflow;

import static io.zerohop.triage.support.TestData.ANANYA;
import static io.zerohop.triage.support.TestData.RAHUL;
import static io.zerohop.triage.support.TestData.RAHUL_PEER;
import static io.zerohop.triage.support.TestData.TESSA;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.zerohop.triage.admin.AuditedSettingsService;
import io.zerohop.triage.common.ApiException;
import io.zerohop.triage.support.ServiceTestBase;
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpStatus;

class QueueServiceTest extends ServiceTestBase {
    @Autowired
    QueueService queue;
    @Autowired
    TicketQueryService queries;
    @Autowired
    ExpectedWorkRefresher refresher;
    @Autowired
    AuditedSettingsService settings;

    long nextId = 1;

    /** A QUEUED network_ops ticket of the given intent created ageH hours ago. */
    long queued(String arm, String intent, double ageH) {
        Instant created = clock.instant().minus(Duration.ofMinutes((long) (ageH * 60)));
        long id = nextId++;
        jdbc.update("insert into tickets(id, requester_id, text, selected_category, intent, category, team, status, arm, routing_decision, "
                        + "created_at, updated_at, sla_due_at) values (?,?,?,?,?,?,?,?,?,?,?,?,?)", id, arm.equals("treatment") ? TESSA : ANANYA,
                intent + " ticket", "vpn_access", intent, "vpn_access", "network_ops", "queued", arm, "auto", Timestamp.from(created),
                Timestamp.from(created), Timestamp.from(created.plus(Duration.ofHours(24))));
        return id;
    }

    @Test
    void takeNextGivesTheSmallestJobFirst() {
        queued("treatment", "laptop_hardware", 3);   // 5.0 h
        long small = queued("treatment", "vpn_mfa", 1); // 0.5 h
        queued("treatment", "vpn_connectivity", 2);  // 2.0 h
        Ticket t = queue.takeNext(person(RAHUL));
        assertThat(t.getId()).isEqualTo(small);
        assertThat(t.getStatus()).isEqualTo(TicketStatus.IN_PROGRESS);
        assertThat(t.getAssigneeId()).isEqualTo(RAHUL);
        assertThat(count("select count(*) from ticket_events where ticket_id = ? and type = 'claimed'", small)).isEqualTo(1);
    }

    @Test
    void aTicketOverTheEightHourGuardGoesFirst() {
        long old = queued("treatment", "laptop_hardware", 9);
        queued("treatment", "vpn_mfa", 1);
        assertThat(queue.takeNext(person(RAHUL)).getId()).isEqualTo(old);
    }

    @Test
    void controlTicketsStayFifo() {
        long oldest = queued("control", "laptop_hardware", 3);
        queued("control", "vpn_mfa", 1);
        assertThat(queue.takeNext(person(RAHUL)).getId()).isEqualTo(oldest);
    }

    @Test
    void fifoPolicyTurnsSizeAwareOff() {
        long oldest = queued("treatment", "laptop_hardware", 3);
        queued("treatment", "vpn_mfa", 1);
        settings.put(AuditedSettingsService.QUEUE_POLICY, "fifo", "test");
        assertThat(queue.takeNext(person(RAHUL)).getId()).isEqualTo(oldest);
    }

    @Test
    void teamListFollowsTheDispatchOrder() {
        queued("treatment", "laptop_hardware", 3);
        long small = queued("treatment", "vpn_mfa", 1);
        PageView<TicketView> page = queries.list(person(RAHUL), "team", null, null, 0, 25);
        assertThat(page.items().get(0).id()).isEqualTo(small);
        assertThat(page.items().get(0).expectedWorkH()).isEqualTo(0.5);
        assertThat(page.total()).isEqualTo(2);
    }

    @Test
    void emptyQueueIsNotFoundAndNonAgentsAreForbidden() {
        assertThatThrownBy(() -> queue.takeNext(person(RAHUL))).satisfies(e -> assertThat(((ApiException) e).status()).isEqualTo(HttpStatus.NOT_FOUND));
        assertThatThrownBy(() -> queue.takeNext(person(ANANYA))).satisfies(e -> assertThat(((ApiException) e).status()).isEqualTo(HttpStatus.FORBIDDEN));
    }

    @Test
    void twoAgentsTakingAtTheSameTimeNeverGetTheSameTicket() throws Exception {
        for (int round = 0; round < 10; round++) {
            jdbc.update("delete from ticket_events");
            jdbc.update("delete from tickets");
            queued("treatment", "vpn_mfa", 1);
            queued("treatment", "vpn_connectivity", 2);
            CountDownLatch go = new CountDownLatch(1);
            ExecutorService pool = Executors.newFixedThreadPool(2);
            List<Future<Long>> results = new ArrayList<>();
            for (String agent : List.of(RAHUL, RAHUL_PEER)) {
                Callable<Long> take = () -> {
                    go.await();
                    return queue.takeNext(person(agent)).getId();
                };
                results.add(pool.submit(take));
            }
            go.countDown();
            long a = results.get(0).get();
            long b = results.get(1).get();
            pool.shutdown();
            assertThat(a).as("round %d", round).isNotEqualTo(b);
            assertThat(count("select count(*) from tickets where status = 'in_progress'")).isEqualTo(2);
        }
    }

    @Test
    void expectedWorkIsLearnedWeeklyFromResolvedTickets() {
        for (int i = 0; i < 20; i++) {
            long id = queued("treatment", "vpn_mfa", 30);
            Instant claimed = clock.instant().minus(Duration.ofHours(20));
            jdbc.update("insert into ticket_events(ticket_id, at, actor_id, type, data) values (?,?,?,?,?)", id, Timestamp.from(claimed), RAHUL,
                    "claimed", "{}");
            jdbc.update("insert into ticket_events(ticket_id, at, actor_id, type, data) values (?,?,?,?,?)", id,
                    Timestamp.from(claimed.plus(Duration.ofMinutes(i < 10 ? 60 : 90))), RAHUL, "resolved", "{}");
        }
        Map<String, Double> learned = refresher.refresh();
        assertThat(learned).containsEntry("vpn_mfa", 1.25).doesNotContainKey("laptop_hardware");
        assertThat(queue.expectedWorkH("vpn_mfa")).isEqualTo(1.25);
        assertThat(queue.expectedWorkH("laptop_hardware")).isEqualTo(5.0); // too few samples: taxonomy estimate
        assertThat(count("select count(*) from settings_audit where key = 'expectedWork'")).isEqualTo(1);
    }
}
