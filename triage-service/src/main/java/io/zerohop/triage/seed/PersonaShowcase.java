package io.zerohop.triage.seed;

import io.zerohop.triage.common.Json;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;

/**
 * Hand-written requests for the demo personas, inserted after the simulated history so a reviewer who opens the app as
 * a persona finds work in progress instead of an empty list (the history's requesters are anonymous employees). Each
 * one shows a different state and gives another persona something to act on:
 * <ul>
 *   <li>Ananya: Engineering lab VPN, waiting for Erik's approval (Erik's approvals page);</li>
 *   <li>Ananya: account locking every morning, resolved by Identity &amp; Access, waiting for her "Did this fix it?";</li>
 *   <li>Priya: VPN dropping on hotel Wi-Fi, Rahul asked a question (her reply box, Rahul's "Mine" tab).</li>
 * </ul>
 * Times are relative to now so ages and SLA chips look current. Skipped when a persona is missing (another seed file).
 * <p>The rows carry {@code showcase = true}, so the pilot KPIs, drift and expected-work estimates ignore them: hand-written
 * requests must never move a measured result.
 */
final class PersonaShowcase {
    static final int TICKETS = 3;
    static final int EVENTS = 11;
    static final int APPROVALS = 1;
    static final List<String> PEOPLE = List.of("u-emp-6", "u-emp-7", "u-mgr-1", "u-agent-iam", "u-agent-net");

    record Result(int tickets, int events, int approvals, long nextId) {
    }

    private final JdbcTemplate jdbc;

    PersonaShowcase(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Inserts the showcase with ids from {@code firstId}; returns what was written and the next free ticket id. */
    Result insert(long firstId, Instant now) {
        Integer present = jdbc.queryForObject("select count(*) from people where id in ('" + String.join("','", PEOPLE) + "')",
                Integer.class);
        if (present == null || present < PEOPLE.size()) {
            return new Result(0, 0, 0, firstId);
        }
        OffsetDateTime t0 = now.atOffset(ZoneOffset.UTC).truncatedTo(ChronoUnit.SECONDS);
        List<Object[]> events = new ArrayList<>();
        long id = firstId;

        // 1. Ananya · Engineering lab VPN · awaiting Erik's approval
        long vpn = id++;
        OffsetDateTime vpnAt = t0.minusHours(3).minusMinutes(12);
        Map<String, Object> checks = ordered("activeEmployee", true, "managerFound", true, "alreadyMember", false, "profileAllowed", true);
        String action = "vpn.grant:engineering-lab";
        ticket(vpn, "u-emp-6", "I need VPN access to the Engineering lab network so I can run RAN builds against the 5G test bench from home.",
                "vpn_access", "vpn_new_access", "vpn_access", "iam_access", "awaiting_approval", true, true, "auto",
                prediction("vpn_new_access", 0.974, "vpn_connectivity", 0.018, "vpn_mfa", 0.004),
                ordered("vpn_profile", "Engineering lab", "business_reason",
                        "Running RAN software builds against the 5G test bench in the Kista lab during the integration sprint",
                        "needed_until", LocalDate.ofInstant(now, ZoneOffset.UTC).plusDays(45).toString()),
                null, null, vpnAt, vpnAt, null);
        events.add(event(vpn, vpnAt, "u-emp-6", "created", ordered("selectedCategory", "vpn_access")));
        events.add(event(vpn, vpnAt, "system", "routed", ordered("team", "iam_access", "intent", "vpn_new_access", "decision", "auto")));
        events.add(event(vpn, vpnAt, "system", "approval_requested", ordered("approverId", "u-mgr-1", "approverName", "Erik Lindqvist",
                "action", action, "checks", checks)));
        jdbc.update("insert into approvals(ticket_id, approver_id, action, status, escalation_level, requested_at, checks) "
                + "values (?,?,?,'pending',0,?,?)", vpn, "u-mgr-1", action, vpnAt, Json.write(checks));

        // 2. Ananya · account locks every morning · resolved, waiting for her to confirm (outside the pilot: today's routing)
        long lock = id++;
        OffsetDateTime lockAt = t0.minusHours(7).minusMinutes(40);
        OffsetDateTime claimedAt = lockAt.plusMinutes(25);
        OffsetDateTime resolvedAt = t0.minusHours(2).minusMinutes(5);
        ticket(lock, "u-emp-6", "My account gets locked every morning since I changed my password on Monday.",
                "password_reset", "password_reset", "password_reset", "iam_access", "resolved", false, false, "legacy",
                prediction("password_reset", 0.988, "vpn_mfa", 0.006, "vpn_new_access", 0.002, "LEGACY"),
                ordered(), "u-agent-iam", "resolved", lockAt, claimedAt, resolvedAt);
        events.add(event(lock, lockAt, "u-emp-6", "created", ordered("selectedCategory", "password_reset")));
        events.add(event(lock, lockAt, "system", "routed", ordered("team", "iam_access", "decision", "legacy")));
        events.add(event(lock, claimedAt, "u-agent-iam", "claimed", ordered("assigneeId", "u-agent-iam")));
        events.add(event(lock, resolvedAt, "u-agent-iam", "resolved", ordered("resolution",
                "Your phone's mail app still had the old password and kept retrying overnight. I removed the saved account and "
                        + "unlocked you; sign in on the phone once with the new password.")));

        // 3. Priya · VPN drops on hotel Wi-Fi · Rahul asked a question
        long drops = id++;
        OffsetDateTime dropsAt = t0.minusHours(26).minusMinutes(30);
        OffsetDateTime rahulAt = dropsAt.plusMinutes(48);
        OffsetDateTime askedAt = rahulAt.plusMinutes(9);
        ticket(drops, "u-emp-7", "VPN keeps dropping every 20 minutes or so on the hotel Wi-Fi. I have to reconnect in the middle of calls.",
                "vpn_access", "vpn_connectivity", "vpn_access", "network_ops", "awaiting_employee", false, true, "auto",
                prediction("vpn_connectivity", 0.981, "vpn_mfa", 0.009, "vpn_new_access", 0.004),
                ordered("network", "Hotel / public Wi-Fi", "error_message", "Secure gateway has rejected the connection attempt"),
                "u-agent-net", null, dropsAt, rahulAt, null);
        events.add(event(drops, dropsAt, "u-emp-7", "created", ordered("selectedCategory", "vpn_access")));
        events.add(event(drops, dropsAt, "system", "routed", ordered("team", "network_ops", "intent", "vpn_connectivity", "decision", "auto")));
        events.add(event(drops, rahulAt, "u-agent-net", "claimed", ordered("assigneeId", "u-agent-net")));
        events.add(event(drops, askedAt, "u-agent-net", "info_requested", ordered("message",
                "Does it also drop on your phone hotspot? That tells me whether it's the hotel network or the client.")));

        jdbc.batchUpdate("insert into ticket_events(ticket_id, at, actor_id, type, data) values (?,?,?,?,?)", events);
        return new Result(TICKETS, events.size(), APPROVALS, id);
    }

    private void ticket(long id, String requester, String text, String selected, String intent, String category, String team, String status,
                        boolean privileged, boolean pilot, String decision, Map<String, Object> prediction, Map<String, Object> fields, String assignee, String outcome,
                        OffsetDateTime created, OffsetDateTime updated, OffsetDateTime resolved) {
        OffsetDateTime last = resolved != null ? resolved : updated;
        jdbc.update("insert into tickets(id, requester_id, text, selected_category, intent, category, team, status, arm, pilot, privileged, "
                        + "routing_decision, prediction, fields, diagnostics, assignee_id, priority, reroute_count, reopen_count, duplicate_count, "
                        + "outcome, created_at, updated_at, first_assigned_at, resolved_at, sla_due_at, seeded, showcase, version) "
                        + "values (?,?,?,?,?,?,?,?,'treatment',?,?,?,?,?,'{}',?,3,0,0,0,?,?,?,?,?,?,true,true,0)",
                id, requester, text, selected, intent, category, team, status, pilot, privileged, decision, Json.write(prediction), Json.write(fields), assignee,
                outcome, created, last, created, resolved, created.plusHours(24));
    }

    private static Object[] event(long ticket, OffsetDateTime at, String actor, String type, Map<String, Object> data) {
        return new Object[]{ticket, at, actor, type, Json.write(data)};
    }

    private static Map<String, Object> prediction(String top, double p, String second, double p2, String third, double p3) {
        return prediction(top, p, second, p2, third, p3, "AUTO");
    }

    private static Map<String, Object> prediction(String top, double p, String second, double p2, String third, double p3, String decision) {
        return ordered("intent", top, "confidence", p, "top",
                List.of(ordered("intent", top, "p", p), ordered("intent", second, "p", p2), ordered("intent", third, "p", p3)),
                "decision", decision, "modelVersion", "seed");
    }

    private static Map<String, Object> ordered(Object... kv) {
        Map<String, Object> m = new LinkedHashMap<>();
        for (int i = 0; i < kv.length; i += 2) {
            m.put((String) kv[i], kv[i + 1]);
        }
        return m;
    }
}
