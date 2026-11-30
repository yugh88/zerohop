package io.zerohop.triage.seed;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.JsonNode;
import io.zerohop.triage.common.Json;
import io.zerohop.triage.ml.MlClient;
import io.zerohop.triage.support.TestClockConfig;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.servlet.MockMvc;

/** The demo personas open the app to work in progress, and every showcase request can be acted on through the real API. */
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles({"demo", "test"})
@TestPropertySource(properties = "zerohop.seed.enabled=true")
@Import(TestClockConfig.class)
class PersonaShowcaseIT {
    static final String ANANYA = "u-emp-6";
    static final String PRIYA = "u-emp-7";
    static final String ERIK = "u-mgr-1";
    static final String RAHUL = "u-agent-net";
    static final String ADMIN = "u-admin-1";

    @MockBean
    MlClient ml;
    @Autowired
    MockMvc mvc;
    @Autowired
    JdbcTemplate jdbc;

    JsonNode read(String who, String url) throws Exception {
        String body = mvc.perform(get(url).header("X-Demo-User", who)).andExpect(status().isOk()).andReturn().getResponse()
                .getContentAsString();
        return Json.MAPPER.readTree(body);
    }

    JsonNode act(String who, String url, Map<String, ?> body) throws Exception {
        String out = mvc.perform(post(url).header("X-Demo-User", who).contentType(MediaType.APPLICATION_JSON)
                .content(Json.write(body))).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        return Json.MAPPER.readTree(out);
    }

    static JsonNode byStatus(JsonNode page, String status) {
        for (JsonNode t : page.get("items")) {
            if (status.equals(t.get("status").asText())) {
                return t;
            }
        }
        throw new AssertionError("no ticket in status " + status + ": " + page);
    }

    static List<String> texts(JsonNode array, String field) {
        List<String> out = new ArrayList<>();
        array.forEach(n -> out.add(n.get(field).asText()));
        return out;
    }

    @Test
    void personasFindWorkInProgressAndCanActOnIt() throws Exception {
        // Ananya: a VPN request waiting for Erik and an account fix (outside the pilot) waiting for her confirmation
        JsonNode mine = read(ANANYA, "/api/tickets?scope=mine");
        assertThat(mine.get("total").asInt()).isEqualTo(2);
        JsonNode vpn = byStatus(mine, "awaiting_approval");
        JsonNode laptop = byStatus(mine, "resolved");
        assertThat(laptop.get("pilot").asBoolean()).as("resolved showcase stays out of the pilot KPIs").isFalse();
        assertThat(vpn.get("team").get("key").asText()).isEqualTo("iam_access");
        JsonNode laptopDetail = read(ANANYA, "/api/tickets/" + laptop.get("id").asLong());
        assertThat(laptopDetail.get("allowedActions").toString()).contains("confirm", "reopen");
        assertThat(texts(laptopDetail.get("timeline"), "type")).containsExactly("created", "routed", "claimed", "resolved");

        // Erik: Ananya's request is in his inbox with every pre-check passed; approving provisions and resolves it
        JsonNode inbox = read(ERIK, "/api/approvals");
        JsonNode approval = null;
        for (JsonNode a : inbox) {
            if (a.get("ticketId").asLong() == vpn.get("id").asLong()) {
                approval = a;
            }
        }
        assertThat(approval).as("Ananya's approval in Erik's inbox").isNotNull();
        assertThat(approval.get("profile").asText()).isEqualTo("Engineering lab");
        assertThat(approval.get("requester").get("name").asText()).isEqualTo("Ananya Iyer");
        assertThat(approval.get("checks").toString()).contains("\"activeEmployee\":true", "\"alreadyMember\":false",
                "\"profileAllowed\":true");
        JsonNode decided = act(ERIK, "/api/approvals/" + approval.get("id").asLong() + "/decision", Map.of("decision", "approve"));
        assertThat(decided.get("status").asText()).isEqualTo("approved");
        assertThat(read(ANANYA, "/api/tickets/" + vpn.get("id").asLong()).get("timeline").toString()).contains("provisioned");

        // Ananya confirms the fix
        JsonNode closed = act(ANANYA, "/api/tickets/" + laptop.get("id").asLong() + "/actions/confirm",
                Map.of("version", laptopDetail.get("version").asInt(), "csat", 5));
        assertThat(closed.get("status").asText()).isEqualTo("closed");

        // Priya: Rahul asked a question; it is in his "Mine" tab, and her reply sends it back to him
        JsonNode drop = byStatus(read(PRIYA, "/api/tickets?scope=mine"), "awaiting_employee");
        assertThat(read(RAHUL, "/api/tickets?scope=mine").toString()).contains(drop.get("ref").asText());
        JsonNode dropDetail = read(PRIYA, "/api/tickets/" + drop.get("id").asLong());
        assertThat(dropDetail.get("allowedActions").toString()).contains("reply");
        JsonNode replied = act(PRIYA, "/api/tickets/" + drop.get("id").asLong() + "/actions/reply",
                Map.of("version", dropDetail.get("version").asInt(), "message", "Only on the hotel Wi-Fi, the hotspot is fine."));
        assertThat(replied.get("status").asText()).isEqualTo("in_progress");

        // None of it is measured: the dashboard is identical with the showcase rows moved out of the pilot categories,
        // even though Erik's approval just resolved a pilot VPN request.
        JsonNode with = read(ADMIN, "/api/dashboard/summary").get("kpis");
        int moved = jdbc.update("update tickets set category = 'other_unclear', selected_category = 'other_unclear' where showcase = true");
        assertThat(moved).isEqualTo(PersonaShowcase.TICKETS);
        assertThat(read(ADMIN, "/api/dashboard/summary").get("kpis")).isEqualTo(with);
    }
}
