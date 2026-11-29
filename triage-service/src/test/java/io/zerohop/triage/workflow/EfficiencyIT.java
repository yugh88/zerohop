package io.zerohop.triage.workflow;

import static io.zerohop.triage.support.TestData.RAHUL;
import static org.assertj.core.api.Assertions.assertThat;

import io.zerohop.triage.admin.AuditedSettingsService;
import io.zerohop.triage.analytics.KpiCacheEvictor;
import io.zerohop.triage.analytics.KpiService;
import io.zerohop.triage.events.TicketEventPublished;
import io.zerohop.triage.support.ServiceTestBase;
import jakarta.persistence.EntityManagerFactory;
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.HashSet;
import java.util.Set;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.test.context.TestPropertySource;

@TestPropertySource(properties = {"spring.cache.type=caffeine", "spring.jpa.properties.hibernate.generate_statistics=true"})
class EfficiencyIT extends ServiceTestBase {
    @Autowired
    TicketQueryService queries;
    @Autowired
    KpiService kpis;
    @Autowired
    KpiCacheEvictor evictor;
    @Autowired
    ApplicationEventPublisher events;
    @Autowired
    AuditedSettingsService settings;
    @Autowired
    EntityManagerFactory emf;

    long nextId = 1;

    void tickets(int n, String requesterPrefix) {
        for (int i = 0; i < n; i++) {
            String requester = requesterPrefix + i;
            jdbc.update("insert into people(id, name, email, roles) values (?,?,?,?)", requester, "P " + i, requester + "@x", "[\"employee\"]");
            Instant at = clock.instant().minus(Duration.ofMinutes(10L * i + 1));
            jdbc.update("insert into tickets(id, requester_id, text, selected_category, intent, category, team, status, arm, routing_decision, "
                            + "assignee_id, created_at, updated_at) values (?,?,?,?,?,?,?,?,?,?,?,?,?)", nextId++, requester, "vpn", "vpn_access",
                    "vpn_connectivity", "vpn_access", "network_ops", "queued", "treatment", "auto", RAHUL, Timestamp.from(at), Timestamp.from(at));
        }
    }

    long statementsFor(Runnable r) {
        Statistics stats = emf.unwrap(SessionFactory.class).getStatistics();
        stats.clear();
        r.run();
        return stats.getPrepareStatementCount();
    }

    @Test
    void queuePagesDoNotIssueAQueryPerRow() {
        tickets(5, "few-");
        long few = statementsFor(() -> queries.list(person(RAHUL), "team", null, null, 0, 50));
        jdbc.update("delete from tickets");
        tickets(40, "many-");
        long many = statementsFor(() -> queries.list(person(RAHUL), "team", null, null, 0, 50));
        assertThat(many).as("statements for 40 rows vs 5 rows").isEqualTo(few);
    }

    @Test
    void keysetCursorPagesThroughWithoutOverlap() {
        tickets(5, "k-");
        Set<Long> seen = new HashSet<>();
        PageView<TicketView> page = queries.list(person(RAHUL), "mine", null, null, 0, 2, null);
        int pages = 1;
        page.items().forEach(t -> seen.add(t.id()));
        while (page.next() != null) {
            page = queries.list(person(RAHUL), "mine", null, null, 0, 2, page.next());
            page.items().forEach(t -> assertThat(seen.add(t.id())).as("no overlap").isTrue());
            pages++;
        }
        assertThat(seen).hasSize(5);
        assertThat(pages).isEqualTo(3);
    }

    @Test
    void dashboardKpisAreCachedAndEvictedByTicketEventsAtMostEveryTenSeconds() {
        settings.put(AuditedSettingsService.PILOT_START, clock.instant().minus(Duration.ofDays(14)), "test");
        evictor.evictNow();
        KpiService.Summary first = kpis.summary("vpn_access", null, null);
        tickets(3, "c-");
        assertThat(kpis.summary("vpn_access", null, null)).isSameAs(first); // cached
        clock.advance(Duration.ofSeconds(11));
        events.publishEvent(new TicketEventPublished("e1", 1, "created", "{}"));
        KpiService.Summary second = kpis.summary("vpn_access", null, null);
        assertThat(second).isNotSameAs(first);
        events.publishEvent(new TicketEventPublished("e2", 1, "created", "{}")); // within 10 s: no eviction
        assertThat(kpis.summary("vpn_access", null, null)).isSameAs(second);
    }
}
