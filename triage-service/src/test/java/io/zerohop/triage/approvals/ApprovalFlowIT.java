package io.zerohop.triage.approvals;

import static io.zerohop.triage.support.TestData.ANANYA;
import static io.zerohop.triage.support.TestData.ERIK;
import static io.zerohop.triage.support.TestData.LARS;
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.JsonNode;
import io.zerohop.triage.events.OutboxRelay;
import io.zerohop.triage.support.ApiTestBase;
import io.zerohop.triage.support.Fixtures;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

/** The demo story: "VPN won't connect" from u-emp-6 -> diagnostics: no entitlement -> Erik approves -> resolved. */
class ApprovalFlowIT extends ApiTestBase {
    @Autowired
    SimulatedProvisioningAdapter provisioning;
    @Autowired
    OutboxRelay relay;

    @BeforeEach
    void cleanProvisioning() {
        provisioning.reset();
    }

    @Test
    void erikApprovesFromTheNotificationWithoutSigningIn() throws Exception {
        classifyAs(Fixtures.vpnNewAccess());
        postAs(ANANYA, "/api/tickets", Map.of("text", "I need VPN access", "fields",
                Map.of("vpn_profile", "Corporate (standard)", "business_reason", "Remote work"))).andExpect(status().isCreated());
        JsonNode note = body(getAs(ERIK, "/api/approvals/notifications").andExpect(status().isOk())
                .andExpect(jsonPath("$[0].message").value("Ananya Iyer asks for Corporate (standard) VPN"))).get(0);
        getAs(ANANYA, "/api/approvals/notifications").andExpect(status().isForbidden());
        // A feed: the newest request first, and only as many as asked for (tokens are issued per returned item)
        classifyAs(Fixtures.vpnNewAccess());
        postAs(ANANYA, "/api/tickets", Map.of("text", "VPN access for the lab too", "fields",
                Map.of("vpn_profile", "Engineering lab", "business_reason", "Lab work"))).andExpect(status().isCreated());
        getAs(ERIK, "/api/approvals/notifications?limit=1").andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(1))
                .andExpect(jsonPath("$[0].message").value("Ananya Iyer asks for Engineering lab VPN"));
        // The link page previews without signing in and without using the link
        mvc.perform(org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post("/api/approvals/act/preview")
                        .contentType(org.springframework.http.MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(Map.of("token", note.get("approveToken").asText()))))
                .andExpect(status().isOk()).andExpect(jsonPath("$.decision").value("approve"))
                .andExpect(jsonPath("$.approval.requester.name").value("Ananya Iyer"));
        // No X-Demo-User header: the signed token is the credential
        mvc.perform(org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post("/api/approvals/act")
                        .contentType(org.springframework.http.MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(Map.of("token", note.get("approveToken").asText()))))
                .andExpect(status().isOk()).andExpect(jsonPath("$.status").value("approved"));
        mvc.perform(org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post("/api/approvals/act")
                        .contentType(org.springframework.http.MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(Map.of("token", note.get("approveToken").asText()))))
                .andExpect(status().isConflict());
    }

    @Test
    void vpnTicketBecomesAnApprovalThatErikApproves() throws Exception {
        classifyAs(Fixtures.vpnConnectivity());
        JsonNode analysis = body(postAs(ANANYA, "/api/intake/analyze", Map.of("text", "VPN won't connect from home since this morning"))
                .andExpect(jsonPath("$.routedTeam.label").value("Identity & Access"))
                .andExpect(jsonPath("$.check.corrected.because").value("No VPN entitlement on account")));
        JsonNode t = body(postAs(ANANYA, "/api/tickets", Map.of("text", "VPN won't connect from home since this morning",
                "analysisId", analysis.get("analysisId").asText(),
                "fields", Map.of("vpn_profile", "Corporate (standard)", "business_reason", "Working from home this week")))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.intent").value("vpn_new_access"))
                .andExpect(jsonPath("$.status").value("awaiting_approval"))
                .andExpect(jsonPath("$.approval.approver.name").value("Erik Lindqvist")));
        long ticketId = t.get("id").asLong();

        // Lars is not an approver
        getAs(LARS, "/api/approvals").andExpect(status().isForbidden());
        JsonNode inbox = body(getAs(ERIK, "/api/approvals?status=pending").andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(1))
                .andExpect(jsonPath("$[0].requester.name").value("Ananya Iyer"))
                .andExpect(jsonPath("$[0].checks.alreadyMember").value(false))
                .andExpect(jsonPath("$[0].checks.activeEmployee").value(true))
                .andExpect(jsonPath("$[0].businessReason").value("Working from home this week")));
        getAs(ERIK, "/api/approvals/count").andExpect(jsonPath("$.pending").value(1));
        long approvalId = inbox.get(0).get("id").asLong();

        postAs(ERIK, "/api/approvals/" + approvalId + "/decision", Map.of("decision", "maybe")).andExpect(status().isBadRequest());
        postAs(ERIK, "/api/approvals/" + approvalId + "/decision", Map.of("decision", "deny")).andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.errors.reason").exists());
        postAs(ERIK, "/api/approvals/" + approvalId + "/decision", Map.of("decision", "approve"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.status").value("approved"))
                .andExpect(jsonPath("$.ticketStatus").value("resolved"));

        getAs(ANANYA, "/api/tickets/" + ticketId).andExpect(jsonPath("$.status").value("resolved"))
                .andExpect(jsonPath("$.outcome").value("access_granted"))
                .andExpect(jsonPath("$.allowedActions").value(org.hamcrest.Matchers.hasItems("confirm", "reopen")));
        assertThat(provisioning.executed()).hasSize(1);
        List<String> outbox = jdbc.queryForList("select type from outbox where aggregate_id = ? order by id", String.class, ticketId);
        assertThat(outbox).containsSubsequence("intent_corrected", "approval_requested", "approval_decided", "provisioned", "resolved");
        assertThat(relay.relayOnce()).isEqualTo(outbox.size());
        getAs(ERIK, "/api/approvals?status=pending").andExpect(jsonPath("$.length()").value(0));
    }

    @Test
    void meNamesTheBackupApprover() throws Exception {
        getAs(ERIK, "/api/me").andExpect(status().isOk()).andExpect(jsonPath("$.delegate").doesNotExist());
        jdbc.update("update people set delegate_id = ? where id = ?", ANANYA, ERIK);
        getAs(ERIK, "/api/me").andExpect(jsonPath("$.delegate.id").value(ANANYA))
                .andExpect(jsonPath("$.delegate.name").value("Ananya Iyer"));
    }
}
