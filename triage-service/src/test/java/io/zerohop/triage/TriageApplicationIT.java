package io.zerohop.triage;

import static org.assertj.core.api.Assertions.assertThat;

import io.zerohop.triage.taxonomy.Taxonomy;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
class TriageApplicationIT {
    @Autowired
    Taxonomy taxonomy;
    @Autowired
    JdbcTemplate jdbc;

    @Test
    void contextLoadsOnH2WithFlywaySchema() {
        assertThat(taxonomy.intents()).hasSize(11);
        Integer tables = jdbc.queryForObject(
                "select count(*) from information_schema.tables where table_schema = 'public' and table_name in "
                        + "('people','tickets','ticket_events','approvals','outbox','settings','reroute_feedback','analyses','settings_audit')",
                Integer.class);
        assertThat(tables).isEqualTo(9);
    }

    @Autowired
    io.zerohop.triage.people.PersonRepository people;
    @Autowired
    io.zerohop.triage.workflow.TicketRepository tickets;

    @Test
    void entitiesRoundTripThroughJsonConverters() {
        people.save(new io.zerohop.triage.people.Person("p-1", "Test Person", "t@example.com", java.util.List.of("employee"), null, null,
                "Kista", "Engineer"));
        var t = new io.zerohop.triage.workflow.Ticket("p-1", "vpn down", "vpn_access", io.zerohop.triage.routing.Arm.TREATMENT,
                java.time.Instant.parse("2026-11-01T10:00:00Z"));
        t.setCategory("vpn_access");
        t.setTeam("network_ops");
        t.setStatus(io.zerohop.triage.workflow.TicketStatus.QUEUED);
        t.setRoutingDecision("auto");
        t.setFields(java.util.Map.of("network", "Home Wi-Fi"));
        long id = tickets.saveAndFlush(t).getId();
        var back = tickets.findById(id).orElseThrow();
        assertThat(back.getFields()).containsEntry("network", "Home Wi-Fi");
        assertThat(back.getStatus()).isEqualTo(io.zerohop.triage.workflow.TicketStatus.QUEUED);
        assertThat(back.getRef()).isEqualTo("ZH-" + (10000 + id));
        assertThat(people.findById("p-1").orElseThrow().getRoles()).containsExactly("employee");
        assertThat(jdbc.queryForObject("select status from tickets where id = ?", String.class, id)).isEqualTo("queued");
    }
}
