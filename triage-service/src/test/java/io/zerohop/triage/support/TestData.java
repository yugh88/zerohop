package io.zerohop.triage.support;

import org.springframework.jdbc.core.JdbcTemplate;

/** Resets the database to the demo personas (same ids as contracts/demo-seed.json). */
public final class TestData {
    public static final String ANANYA = "u-emp-6";      // employee, treatment, manager Erik, no VPN groups
    public static final String LARS = "u-emp-1";        // employee, control
    public static final String ERIK = "u-mgr-1";        // approver, manager of Ananya and Lars
    public static final String KARIN = "u-dir-1";       // director, Erik's manager
    public static final String RAHUL = "u-agent-net";   // network_ops agent
    public static final String RAHUL_PEER = "u-ag-network_ops-0";
    public static final String SOFIA = "u-agent-iam";   // iam_access agent
    public static final String VIKRAM = "u-agent-euc";  // euc_support agent
    public static final String MAJA = "u-agent-hw";     // hardware agent
    public static final String NEHA = "u-agent-sd";     // service desk triage agent
    public static final String YUGH = "u-admin-1";      // admin + analyst
    public static final String NO_MANAGER = "u-emp-nomgr";
    public static final String TESSA = "u-test-3";      // treatment, unlocked, has VPN groups, healthy laptop
    public static final String LOCKED = "u-test-6";     // treatment, account locked
    public static final String WORN = "u-test-8";       // treatment, battery 48%, 3 thermal shutdowns
    public static final String PRIYA = "u-emp-7";       // treatment demo persona: VPN entitlement, unlocked, MFA enrolled
    public static final String HEALTHY = "u-test-5";    // treatment, healthy laptop with free disk
    public static final String NO_MFA = "u-test-82";    // treatment, VPN entitlement, unlocked, no MFA method

    private TestData() {
    }

    public static void reset(JdbcTemplate jdbc) {
        jdbc.update("update people set delegate_id = null, manager_id = null");
        for (String table : new String[]{"outbox", "reroute_feedback", "approval_action_tokens", "approvals", "ticket_events", "analyses",
                "tickets", "settings_audit", "settings", "people"}) {
            jdbc.update("delete from " + table);
        }
        person(jdbc, KARIN, "Karin Berg", "[\"employee\",\"approver\"]", null, null, "Director");
        person(jdbc, ERIK, "Erik Lindqvist", "[\"employee\",\"approver\"]", null, KARIN, "Engineering Manager");
        person(jdbc, ANANYA, "Ananya Iyer", "[\"employee\"]", null, ERIK, "RAN Software Engineer");
        person(jdbc, LARS, "Lars Johansson", "[\"employee\"]", null, ERIK, "Cloud RAN Engineer");
        person(jdbc, NO_MANAGER, "Nomgr Person", "[\"employee\"]", null, null, "Engineer");
        person(jdbc, TESSA, "Tessa Test", "[\"employee\"]", null, ERIK, "Engineer");
        person(jdbc, LOCKED, "Locked Test", "[\"employee\"]", null, ERIK, "Engineer");
        person(jdbc, WORN, "Worn Test", "[\"employee\"]", null, ERIK, "Engineer");
        person(jdbc, PRIYA, "Priya Menon", "[\"employee\"]", null, ERIK, "Packet Core Engineer");
        person(jdbc, HEALTHY, "Healthy Test", "[\"employee\"]", null, ERIK, "Engineer");
        person(jdbc, NO_MFA, "Nomfa Test", "[\"employee\"]", null, ERIK, "Engineer");
        person(jdbc, RAHUL, "Rahul Nair", "[\"agent\"]", "network_ops", null, "Network Engineer");
        person(jdbc, RAHUL_PEER, "Peer Agent", "[\"agent\"]", "network_ops", null, "Support Engineer");
        person(jdbc, SOFIA, "Sofia Andersson", "[\"agent\"]", "iam_access", null, "IAM Analyst");
        person(jdbc, VIKRAM, "Vikram Rao", "[\"agent\"]", "euc_support", null, "EUC Specialist");
        person(jdbc, MAJA, "Maja Nilsson", "[\"agent\"]", "hardware_services", null, "Hardware Technician");
        person(jdbc, NEHA, "Neha Gupta", "[\"agent\"]", "service_desk", null, "Service Desk Triage");
        person(jdbc, "u-agent-sec", "Sec Agent", "[\"agent\"]", "security_ops", null, "Security Analyst");
        person(jdbc, YUGH, "Yugh Juneja", "[\"admin\",\"analyst\"]", null, null, "Pilot Lead");
    }

    private static void person(JdbcTemplate jdbc, String id, String name, String roles, String team, String manager, String title) {
        jdbc.update("insert into people(id, name, email, roles, team, manager_id, site, title) values (?,?,?,?,?,?,?,?)", id, name,
                id + "@example.com", roles, team, manager, "Kista", title);
    }
}
