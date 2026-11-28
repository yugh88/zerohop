package io.zerohop.triage.intake;

import static io.zerohop.triage.support.TestData.ANANYA;
import static io.zerohop.triage.support.TestData.LARS;
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyMap;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;

import io.zerohop.triage.routing.Arm;
import io.zerohop.triage.routing.DecisionType;
import io.zerohop.triage.support.Fixtures;
import io.zerohop.triage.support.ServiceTestBase;
import io.zerohop.triage.workflow.TicketStatus;
import io.zerohop.triage.workflow.TicketView;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

class IntakeServiceTest extends ServiceTestBase {
    @Autowired
    IntakeService intake;

    AnalyzeResponse analyze(String who, String text) {
        return intake.analyze(people.findById(who).orElseThrow(), new AnalyzeRequest(text, null));
    }

    @Test
    void confidentVpnTextIsAutoRoutedWithThatIntentsFields() {
        when(ml.classify(anyString())).thenReturn(Optional.of(Fixtures.vpnConnectivity()));
        AnalyzeResponse r = analyze(io.zerohop.triage.support.TestData.TESSA, "AnyConnect stuck on connecting");
        assertThat(r.arm()).isEqualTo(Arm.TREATMENT);
        assertThat(r.decision()).isEqualTo(DecisionType.AUTO);
        assertThat(r.check().corrected()).isNull(); // Tessa has a VPN group
        assertThat(r.routedTeam().key()).isEqualTo("network_ops");
        assertThat(r.routedTeam().label()).isEqualTo("Network Operations");
        assertThat(r.fields()).extracting("key").containsExactly("error_message", "network");
        assertThat(r.prediction().intentLabel()).isEqualTo("VPN not connecting");
        assertThat(r.question()).isNull();
        assertThat(r.mlAvailable()).isTrue();
        assertThat(r.analysisId()).isNotBlank();
    }

    @Test
    void diagnosticsAtIntakeShowTheCorrectionBeforeTheEmployeeSends() {
        // Ananya has no VPN group: "won't connect" is really an access request, so she answers the access fields now.
        when(ml.classify(anyString())).thenReturn(Optional.of(Fixtures.vpnConnectivity()));
        AnalyzeResponse r = analyze(ANANYA, "VPN won't connect from home since this morning");
        assertThat(r.decision()).isEqualTo(DecisionType.AUTO);
        assertThat(r.check().corrected().intent()).isEqualTo("vpn_new_access");
        assertThat(r.check().corrected().because()).isEqualTo("No VPN entitlement on account");
        assertThat(r.routedTeam().label()).isEqualTo("Identity & Access");
        assertThat(r.fields()).extracting("key").containsExactly("vpn_profile", "business_reason", "needed_until");
        assertThat(r.privileged()).isTrue();
        assertThat(r.approver().name()).isEqualTo("Erik Lindqvist");
        assertThat(r.guidedFixes()).isEmpty(); // connectivity tips cannot help without access
    }

    @Test
    void laptopDiagnosticsAtIntakeGivePersonalAdvice() {
        when(ml.classify(anyString())).thenReturn(Optional.of(Fixtures.laptopSlow()));
        AnalyzeResponse r = analyze(io.zerohop.triage.support.TestData.WORN, "laptop really slow");
        assertThat(r.check().source()).isEqualTo("endpoint");
        assertThat(r.check().corrected().intent()).isEqualTo("laptop_hardware");
        assertThat(r.routedTeam().key()).isEqualTo("hardware_services");
        assertThat(r.check().findings()).isNotEmpty();
    }

    @Test
    void theQuestionMarksTheOptionTheEmployeesAccountPointsTo() {
        when(ml.classify(anyString())).thenReturn(Optional.of(Fixtures.vpnAmbiguous()));
        AnalyzeResponse ananya = analyze(ANANYA, "vpn issue");
        assertThat(ananya.question().options()).filteredOn(AnalyzeResponse.Option::suggested).extracting("intent")
                .containsExactly("vpn_new_access");
        AnalyzeResponse tessa = analyze(io.zerohop.triage.support.TestData.TESSA, "vpn issue");
        assertThat(tessa.question().options()).noneMatch(AnalyzeResponse.Option::suggested);
    }

    @Test
    void ambiguousTextAsksOneQuestionWithFieldsPerOption() {
        when(ml.classify(anyString())).thenReturn(Optional.of(Fixtures.vpnAmbiguous()));
        AnalyzeResponse r = analyze(ANANYA, "vpn issue");
        assertThat(r.decision()).isEqualTo(DecisionType.ASK);
        assertThat(r.question().options()).extracting("intent").containsExactly("vpn_new_access", "vpn_mfa", "vpn_connectivity");
        assertThat(r.question().options().get(0).label()).isEqualTo("I need VPN access I don't have yet");
        assertThat(r.question().options().get(0).privileged()).isTrue();
        assertThat(r.question().options().get(2).fields()).extracting("key").contains("network");
        assertThat(r.fields()).isEmpty();
        assertThat(r.routedTeam()).isNull();
    }

    @Test
    void unclearTextGoesToHumanTriage() {
        when(ml.classify(anyString())).thenReturn(Optional.of(Fixtures.unclear()));
        AnalyzeResponse r = intake.analyze(people.findById(ANANYA).orElseThrow(), new AnalyzeRequest("help pls", "vpn_access"));
        assertThat(r.decision()).isEqualTo(DecisionType.TRIAGE);
        assertThat(r.routedTeam()).isNull();
        assertThat(r.question()).isNull();
    }

    @Test
    void privilegedAutoRouteNamesTheApprovingManager() {
        when(ml.classify(anyString())).thenReturn(Optional.of(Fixtures.vpnNewAccess()));
        AnalyzeResponse r = analyze(ANANYA, "I need VPN access for the lab");
        assertThat(r.privileged()).isTrue();
        assertThat(r.approver().name()).isEqualTo("Erik Lindqvist");
    }

    @Test
    void guidedFixesAreOnlyForIntentsTheDecisionConsidered() {
        // Found in the live demo: "vpn issue" surfaced a laptop-hardware article because KB lexical scores are relative.
        when(ml.classify(anyString())).thenReturn(Optional.of(Fixtures.vpnAmbiguous()));
        io.zerohop.triage.ml.dto.KbArticle hardware = new io.zerohop.triage.ml.dto.KbArticle("KB-203", "laptop_hardware",
                "Battery, screen or keyboard problems", List.of("Battery"), null, 0.5);
        io.zerohop.triage.ml.dto.KbArticle vpn = new io.zerohop.triage.ml.dto.KbArticle("KB-101", "vpn_connectivity",
                "VPN won't connect", List.of("Reconnect"), null, 0.45);
        when(ml.searchKb(anyString(), anyMap(), anyInt())).thenReturn(List.of(hardware, vpn));
        AnalyzeResponse ask = analyze(ANANYA, "vpn issue");
        assertThat(ask.guidedFixes()).extracting("id").containsExactly("KB-101");

        when(ml.classify(anyString())).thenReturn(Optional.of(Fixtures.laptopSlow()));
        assertThat(analyze(ANANYA, "laptop slow").guidedFixes()).isEmpty(); // neither article is about laptop_slow
    }

    @Test
    void controlArmGetsLegacyWithNothingExposed() {
        when(ml.classify(anyString())).thenReturn(Optional.of(Fixtures.vpnConnectivity()));
        when(ml.searchKb(anyString(), anyMap(), anyInt())).thenReturn(List.of(Fixtures.laptopFix()));
        AnalyzeResponse r = analyze(LARS, "AnyConnect stuck on connecting");
        assertThat(r.arm()).isEqualTo(Arm.CONTROL);
        assertThat(r.decision()).isEqualTo(DecisionType.LEGACY);
        assertThat(r.prediction()).isNull();
        assertThat(r.question()).isNull();
        assertThat(r.guidedFixes()).isEmpty();
        assertThat(r.duplicates()).isEmpty();
        assertThat(r.routedTeam()).isNull();
    }

    @Test
    void mlDownFallsBackToLegacyWithoutError() {
        when(ml.classify(anyString())).thenReturn(Optional.empty());
        AnalyzeResponse r = analyze(ANANYA, "VPN won't connect from home");
        assertThat(r.decision()).isEqualTo(DecisionType.LEGACY);
        assertThat(r.reason()).isEqualTo("ml_unavailable");
        assertThat(r.mlAvailable()).isFalse();
        assertThat(r.prediction()).isNull();
        assertThat(r.guidedFixes()).isEmpty();
    }

    @Test
    void guidedFixIsOfferedAndThatFixedItCreatesSelfResolvedTicket() {
        when(ml.classify(anyString())).thenReturn(Optional.of(Fixtures.laptopSlow()));
        when(ml.searchKb(anyString(), anyMap(), anyInt())).thenReturn(List.of(Fixtures.laptopFix()));
        AnalyzeResponse r = analyze(ANANYA, "my laptop is really slow and the fan is loud");
        assertThat(r.guidedFixes()).singleElement().satisfies(f -> assertThat(f.selfService().action()).isEqualTo("health_check"));
        TicketView t = intake.selfResolved(people.findById(ANANYA).orElseThrow(), new SelfResolvedRequest(r.analysisId(), "KB-201"));
        assertThat(t.status()).isEqualTo(TicketStatus.SELF_RESOLVED);
        assertThat(t.intent()).isEqualTo("laptop_slow");
        assertThat(t.resolvedAt()).isNotNull();
        assertThat(t.timeline()).extracting("type").containsExactly("created", "classified", "self_resolved");
        // Idempotent per analysis: a second click does not create a second ticket.
        TicketView again = intake.selfResolved(people.findById(ANANYA).orElseThrow(), new SelfResolvedRequest(r.analysisId(), "KB-201"));
        assertThat(again.id()).isEqualTo(t.id());
    }
}
