package io.zerohop.triage.config;

import static io.zerohop.triage.support.TestData.ANANYA;
import static io.zerohop.triage.support.TestData.ERIK;
import static io.zerohop.triage.support.TestData.LARS;
import static io.zerohop.triage.support.TestData.RAHUL;
import static io.zerohop.triage.support.TestData.TESSA;
import static io.zerohop.triage.support.TestData.VIKRAM;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.JsonNode;
import io.zerohop.triage.support.ApiTestBase;
import io.zerohop.triage.support.Fixtures;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;

/** docs/08 section 10 security cases, demo profile (X-Demo-User). */
class SecurityIT extends ApiTestBase {
    int version;

    long vpnTicket() throws Exception {
        classifyAs(Fixtures.vpnConnectivity());
        JsonNode t = body(postAs(TESSA, "/api/tickets", Map.of("text", "AnyConnect stuck", "fields", Map.of("network", "Office")))
                .andExpect(status().isCreated()));
        version = t.get("version").asInt();
        return t.get("id").asLong();
    }

    @Test
    void employeeCannotReadAnotherEmployeesTicket() throws Exception {
        long id = vpnTicket();
        getAs(TESSA, "/api/tickets/" + id).andExpect(status().isOk());
        getAs(LARS, "/api/tickets/" + id).andExpect(status().isForbidden()).andExpect(jsonPath("$.title").value("Forbidden"));
        getAs(LARS, "/api/tickets?scope=mine").andExpect(jsonPath("$.total").value(0));
    }

    @Test
    void agentCannotActOnAnotherTeamsTicket() throws Exception {
        long id = vpnTicket();
        getAs(VIKRAM, "/api/tickets/" + id).andExpect(status().isForbidden());
        postAs(VIKRAM, "/api/tickets/" + id + "/actions/claim", Map.of("version", version)).andExpect(status().isForbidden());
        postAs(RAHUL, "/api/tickets/" + id + "/actions/claim", Map.of("version", version)).andExpect(status().isOk());
    }

    @Test
    void rolesGateEndpoints() throws Exception {
        postAs(RAHUL, "/api/intake/analyze", Map.of("text", "vpn")).andExpect(status().isForbidden()); // agents don't raise tickets here
        postAs(RAHUL, "/api/tickets", Map.of("text", "vpn")).andExpect(status().isForbidden());
        getAs(ANANYA, "/api/approvals").andExpect(status().isForbidden());
        getAs(ERIK, "/api/approvals").andExpect(status().isOk());
        getAs(ANANYA, "/api/tickets?scope=team").andExpect(status().isForbidden());
        getAs(RAHUL, "/api/tickets?scope=triage").andExpect(status().isForbidden());
        getAs(RAHUL, "/api/tickets?scope=all").andExpect(status().isForbidden());
        getAs(ANANYA, "/api/dashboard/summary").andExpect(status().isForbidden());
    }

    @Test
    void unauthenticatedAndUnknownUsersAreRejected() throws Exception {
        mvc.perform(get("/api/me")).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/me").header("X-Demo-User", "u-nobody")).andExpect(status().isUnauthorized());
        mvc.perform(post("/api/tickets").contentType(MediaType.APPLICATION_JSON).content("{}")).andExpect(status().isUnauthorized());
    }

    @Test
    void publicEndpoints() throws Exception {
        mvc.perform(get("/api/demo/personas")).andExpect(status().isOk()).andExpect(jsonPath("$[0].id").value(ANANYA))
                .andExpect(jsonPath("$[0].arm").value("TREATMENT")).andExpect(jsonPath("$[1].id").value("u-emp-7"))
                .andExpect(jsonPath("$[2].arm").value("CONTROL"));
        mvc.perform(get("/actuator/health")).andExpect(status().isOk());
        mvc.perform(get("/actuator/prometheus")).andExpect(status().isOk());
        mvc.perform(get("/v3/api-docs")).andExpect(status().isOk()).andExpect(jsonPath("$.info.title").value("ZeroHop triage-service"));
    }

    @Test
    void malformedIdempotencyKeyIsRejected() throws Exception {
        mvc.perform(post("/api/tickets").header("X-Demo-User", TESSA).header("Idempotency-Key", "x".repeat(65))
                .contentType(MediaType.APPLICATION_JSON).content("{\"text\":\"vpn\"}")).andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.title").value("Invalid request"));
    }

    @Test
    void malformedJsonIsAProblemDetail() throws Exception {
        mvc.perform(post("/api/tickets").header("X-Demo-User", TESSA).contentType(MediaType.APPLICATION_JSON).content("{nope"))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.detail").value("Malformed JSON body"));
        getAs(TESSA, "/api/tickets/999999").andExpect(status().isNotFound()).andExpect(jsonPath("$.status").value(404));
        getAs(TESSA, "/api/tickets?scope=everything").andExpect(status().isBadRequest());
    }
}
