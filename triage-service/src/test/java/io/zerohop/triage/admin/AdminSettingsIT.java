package io.zerohop.triage.admin;

import static io.zerohop.triage.support.TestData.ANANYA;
import static io.zerohop.triage.support.TestData.YUGH;
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.zerohop.triage.ml.dto.ModelInfo;
import io.zerohop.triage.support.ApiTestBase;
import io.zerohop.triage.support.Fixtures;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.ResultActions;

class AdminSettingsIT extends ApiTestBase {
    @BeforeEach
    void model() {
        when(ml.model()).thenReturn(Optional.of(new ModelInfo("m-1", List.of("vpn_connectivity"), Map.of("vpn_connectivity", 0.85), 0.5,
                0.05, 0.95, Map.of("vpn_connectivity", 0.05), Map.of("vpn_connectivity", 1.0), Map.of("accuracy", 0.946))));
    }

    ResultActions putAs(String who, Object body) throws Exception {
        return mvc.perform(put("/api/admin/settings").header("X-Demo-User", who).contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsString(body)));
    }

    @Test
    void killSwitchSendsTreatmentBackToLegacyAndIsAudited() throws Exception {
        classifyAs(Fixtures.vpnConnectivity());
        postAs(ANANYA, "/api/intake/analyze", Map.of("text", "AnyConnect stuck")).andExpect(jsonPath("$.decision").value("AUTO"));
        putAs(YUGH, Map.of("killSwitch", true)).andExpect(status().isOk()).andExpect(jsonPath("$.killSwitch").value(true))
                .andExpect(jsonPath("$.audit[0].key").value("killSwitch")).andExpect(jsonPath("$.audit[0].actorName").value("Yugh Juneja"));
        postAs(ANANYA, "/api/intake/analyze", Map.of("text", "AnyConnect stuck")).andExpect(jsonPath("$.decision").value("LEGACY"))
                .andExpect(jsonPath("$.reason").value("kill_switch"));
        putAs(YUGH, Map.of("killSwitch", false)).andExpect(status().isOk());
        postAs(ANANYA, "/api/intake/analyze", Map.of("text", "AnyConnect stuck")).andExpect(jsonPath("$.decision").value("AUTO"));
        assertThat(count("select count(*) from settings_audit where key = 'killSwitch'")).isEqualTo(2);
    }

    @Test
    void thresholdOverrideCanOnlyRaiseTheFittedValue() throws Exception {
        putAs(YUGH, Map.of("thresholdOverrides", Map.of("vpn_connectivity", 0.5))).andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.errors['thresholdOverrides.vpn_connectivity']").exists());
        putAs(YUGH, Map.of("thresholdOverrides", Map.of("vpn_connectivity", 0.995))).andExpect(status().isBadRequest());
        putAs(YUGH, Map.of("thresholdOverrides", Map.of("vpn_connectivity", 0.9))).andExpect(status().isOk())
                .andExpect(jsonPath("$.thresholds[?(@.intent == 'vpn_connectivity')].effective").value(0.9));
        // 0.9 now beats the model's 0.85, so a 0.87-confident text is no longer auto-routed (Tessa has VPN access, so her
        // own diagnostics only narrow the question; they don't answer it)
        classifyAs(Fixtures.classification("vpn_connectivity", 0.87, 0.85, 4));
        postAs(io.zerohop.triage.support.TestData.TESSA, "/api/intake/analyze", Map.of("text", "AnyConnect stuck"))
                .andExpect(jsonPath("$.decision").value("ASK"));
    }

    @Test
    void thresholdOverrideNeedsTheModelToCheckAgainst() throws Exception {
        when(ml.model()).thenReturn(Optional.empty());
        putAs(YUGH, Map.of("thresholdOverrides", Map.of("vpn_connectivity", 0.9))).andExpect(status().isServiceUnavailable());
    }

    @Test
    void modesAreValidatedAndAssistModeSuggestsInsteadOfRouting() throws Exception {
        putAs(YUGH, Map.of("modes", Map.of("email_issue", "AUTO"))).andExpect(status().isBadRequest());
        putAs(YUGH, Map.of("modes", Map.of("vpn_access", "ASSIST"))).andExpect(status().isOk()).andExpect(jsonPath("$.modes.vpn_access")
                .value("ASSIST"));
        classifyAs(Fixtures.vpnConnectivity());
        postAs(ANANYA, "/api/intake/analyze", Map.of("text", "AnyConnect stuck")).andExpect(jsonPath("$.decision").value("TRIAGE"))
                .andExpect(jsonPath("$.reason").value("assist"));
    }

    @Test
    void queuePolicyIsValidatedAndAudited() throws Exception {
        putAs(YUGH, Map.of("queuePolicy", "random")).andExpect(status().isBadRequest());
        putAs(YUGH, Map.of("queuePolicy", "fifo")).andExpect(status().isOk()).andExpect(jsonPath("$.queuePolicy").value("fifo"))
                .andExpect(jsonPath("$.audit[0].key").value("queuePolicy"));
    }

    @Test
    void onlyAdminsMaySeeOrChangeSettings() throws Exception {
        getAs(ANANYA, "/api/admin/settings").andExpect(status().isForbidden());
        putAs(ANANYA, Map.of("killSwitch", true)).andExpect(status().isForbidden());
        getAs(YUGH, "/api/admin/settings").andExpect(status().isOk()).andExpect(jsonPath("$.mlAvailable").value(true))
                .andExpect(jsonPath("$.modes.vpn_access").value("AUTO"));
    }

    @Test
    void dashboardEndpointsAreForAdminsAndAnalysts() throws Exception {
        getAs(YUGH, "/api/dashboard/summary").andExpect(status().isOk()).andExpect(jsonPath("$.kpis.length()").value(6));
        getAs(YUGH, "/api/dashboard/timeseries?metric=misroute_rate&category=vpn_access").andExpect(status().isOk());
        getAs(YUGH, "/api/dashboard/model").andExpect(status().isOk()).andExpect(jsonPath("$.modelVersion").value("m-1"));
        getAs(YUGH, "/api/dashboard/routing").andExpect(status().isOk());
        getAs(ANANYA, "/api/dashboard/summary").andExpect(status().isForbidden());
    }
}
