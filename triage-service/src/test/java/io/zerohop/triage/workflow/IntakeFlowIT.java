package io.zerohop.triage.workflow;

import static io.zerohop.triage.support.TestData.RAHUL;
import static io.zerohop.triage.support.TestData.TESSA;
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.JsonNode;
import io.zerohop.triage.support.ApiTestBase;
import io.zerohop.triage.support.Fixtures;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.request.MockMvcRequestBuilders;

/** analyze -> create -> claim -> resolve -> confirm over HTTP, with events and outbox rows in order. */
class IntakeFlowIT extends ApiTestBase {
    @Test
    void employeeToAgentAndBack() throws Exception {
        classifyAs(Fixtures.vpnConnectivity());
        JsonNode analysis = body(postAs(TESSA, "/api/intake/analyze", Map.of("text", "AnyConnect stuck on connecting"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.decision").value("AUTO"))
                .andExpect(jsonPath("$.routedTeam.key").value("network_ops"))
                .andExpect(jsonPath("$.fields[1].key").value("network")));

        String idem = "2b3c4d5e-0000-4000-8000-00000000abcd";
        JsonNode created = body(mvc.perform(MockMvcRequestBuilders.post("/api/tickets").header("X-Demo-User", TESSA)
                        .header("Idempotency-Key", idem).contentType(MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(Map.of("text", "AnyConnect stuck on connecting", "analysisId",
                                analysis.get("analysisId").asText(), "fields", Map.of("network", "Home Wi-Fi"),
                                // a client-sent decision is ignored: there is no such field in the contract
                                "decision", "AUTO"))))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.ref").exists())
                .andExpect(jsonPath("$.status").value("queued"))
                .andExpect(jsonPath("$.team.label").value("Network Operations")));
        long id = created.get("id").asLong();
        // one ML round trip for the analysis; creation reused it (no classify call)
        org.mockito.Mockito.verify(ml, org.mockito.Mockito.times(1)).analyze(org.mockito.ArgumentMatchers.anyString(),
                org.mockito.ArgumentMatchers.any(), org.mockito.ArgumentMatchers.anyInt());
        org.mockito.Mockito.verify(ml, org.mockito.Mockito.never()).classify(org.mockito.ArgumentMatchers.anyString());

        // Double submit with the same key -> 200 and the same ticket
        mvc.perform(MockMvcRequestBuilders.post("/api/tickets").header("X-Demo-User", TESSA).header("Idempotency-Key", idem)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(Map.of("text", "AnyConnect stuck on connecting", "fields", Map.of("network", "Home Wi-Fi")))))
                .andExpect(status().isOk()).andExpect(jsonPath("$.id").value(id));

        getAs(RAHUL, "/api/tickets?scope=team").andExpect(status().isOk()).andExpect(jsonPath("$.items[0].id").value(id));

        JsonNode t = body(postAs(RAHUL, "/api/tickets/" + id + "/actions/claim", Map.of("version", created.get("version").asInt()))
                .andExpect(status().isOk()).andExpect(jsonPath("$.status").value("in_progress")));
        t = body(postAs(RAHUL, "/api/tickets/" + id + "/actions/resolve", Map.of("version", t.get("version").asInt(), "resolution", "Reset"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.status").value("resolved")));
        // stale version -> 409 ProblemDetail
        postAs(TESSA, "/api/tickets/" + id + "/actions/confirm", Map.of("version", 0))
                .andExpect(status().isConflict()).andExpect(jsonPath("$.title").value("Conflict"));
        postAs(TESSA, "/api/tickets/" + id + "/actions/confirm", Map.of("version", t.get("version").asInt(), "csat", 5))
                .andExpect(status().isOk()).andExpect(jsonPath("$.status").value("closed")).andExpect(jsonPath("$.csat").value(5));

        List<String> types = jdbc.queryForList("select type from ticket_events where ticket_id = ? order by id", String.class, id);
        assertThat(types).containsExactly("created", "ticket_status_notified", "classified", "routed", "diagnostics_attached", "assigned",
                "claimed", "ticket_status_notified", "resolved", "ticket_status_notified", "confirmed", "ticket_status_notified");
        List<String> outbox = jdbc.queryForList("select type from outbox where aggregate_id = ? order by id", String.class, id);
        assertThat(outbox).isEqualTo(types);

        getAs(TESSA, "/api/tickets?scope=mine").andExpect(jsonPath("$.total").value(1)).andExpect(jsonPath("$.items[0].status").value("closed"));
    }

    @Test
    void validationErrorsAreProblemDetailsWithFieldErrors() throws Exception {
        classifyAs(Fixtures.vpnConnectivity());
        postAs(TESSA, "/api/tickets", Map.of("text", "AnyConnect stuck"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.errors['fields.network']").exists())
                .andExpect(jsonPath("$.title").value("Invalid request"));
        postAs(TESSA, "/api/tickets", Map.of("text", ""))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.errors.text").exists());
    }

    @Test
    void taxonomyAndMeAreAvailable() throws Exception {
        getAs(TESSA, "/api/taxonomy").andExpect(status().isOk()).andExpect(jsonPath("$.intents.length()").value(11))
                .andExpect(jsonPath("$.rerouteReasons[0].key").value("wrong_intent"))
                .andExpect(jsonPath("$.routing.triageTeam").value("service_desk"));
        getAs(TESSA, "/api/me").andExpect(status().isOk()).andExpect(jsonPath("$.arm").value("TREATMENT"))
                .andExpect(jsonPath("$.manager.name").value("Erik Lindqvist"));
    }
}
