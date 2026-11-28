package io.zerohop.triage.intake;

import static io.zerohop.triage.support.TestData.ANANYA;
import static io.zerohop.triage.support.TestData.HEALTHY;
import static io.zerohop.triage.support.TestData.LARS;
import static io.zerohop.triage.support.TestData.NO_MFA;
import static io.zerohop.triage.support.TestData.PRIYA;
import static io.zerohop.triage.support.TestData.TESSA;
import static io.zerohop.triage.support.TestData.WORN;
import static org.assertj.core.api.Assertions.assertThat;

import io.zerohop.triage.admin.AuditedSettingsService;
import io.zerohop.triage.routing.DecisionType;
import io.zerohop.triage.routing.Mode;
import io.zerohop.triage.support.Fixtures;
import io.zerohop.triage.support.ServiceTestBase;
import io.zerohop.triage.workflow.CreateTicketRequest;
import io.zerohop.triage.workflow.TicketService;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

/** O5: each row of the question-rule table, plus no match, ASSIST mode, control arm and creation consistency. */
class QuestionNarrowerTest extends ServiceTestBase {
    @Autowired
    IntakeService intake;
    @Autowired
    TicketService tickets;
    @Autowired
    AuditedSettingsService settings;

    AnalyzeResponse analyze(String who, String text) {
        return intake.analyze(person(who), new AnalyzeRequest(text, null));
    }

    @Test
    void noVpnEntitlementDecidesNewAccess() {
        classifyAs(Fixtures.vpnAmbiguous());
        AnalyzeResponse r = analyze(ANANYA, "vpn issue");
        assertThat(r.decision()).isEqualTo(DecisionType.AUTO);
        assertThat(r.reason()).isEqualTo("diagnostics_disambiguated");
        assertThat(r.question()).isNull();
        assertThat(r.routedTeam().key()).isEqualTo("iam_access");
        assertThat(r.fields()).extracting("key").contains("vpn_profile", "business_reason");
    }

    @Test
    void entitledAndUnlockedDropsNewAccessButStillAsks() {
        classifyAs(Fixtures.vpnAmbiguous());
        AnalyzeResponse r = analyze(PRIYA, "vpn issue");
        assertThat(r.decision()).isEqualTo(DecisionType.ASK);
        assertThat(r.reason()).isEqualTo("diagnostics_narrowed");
        assertThat(r.question().options()).extracting("intent").containsExactly("vpn_mfa", "vpn_connectivity");
    }

    @Test
    void noMfaMethodDecidesMfa() {
        classifyAs(Fixtures.vpnAmbiguous());
        AnalyzeResponse r = analyze(NO_MFA, "vpn issue");
        assertThat(r.decision()).isEqualTo(DecisionType.AUTO);
        assertThat(r.prediction()).isNotNull();
        assertThat(r.routedTeam().key()).isEqualTo("iam_access");
        assertThat(r.reason()).isEqualTo("diagnostics_disambiguated");
    }

    @Test
    void hardwareSignsDecideHardware() {
        classifyAs(Fixtures.laptopAmbiguous());
        AnalyzeResponse r = analyze(WORN, "laptop problem");
        assertThat(r.decision()).isEqualTo(DecisionType.AUTO);
        assertThat(r.routedTeam().key()).isEqualTo("hardware_services");
    }

    @Test
    void lowDiskDecidesDisk() {
        classifyAs(Fixtures.laptopAmbiguous());
        AnalyzeResponse r = analyze(TESSA, "laptop problem");
        assertThat(r.decision()).isEqualTo(DecisionType.AUTO);
        assertThat(r.routedTeam().key()).isEqualTo("euc_support");
        assertThat(r.fields()).isEmpty(); // laptop_disk has no fields
    }

    @Test
    void noMatchingDiagnosticKeepsTheQuestion() {
        classifyAs(Fixtures.laptopAmbiguous());
        AnalyzeResponse r = analyze(HEALTHY, "laptop problem");
        assertThat(r.decision()).isEqualTo(DecisionType.ASK);
        assertThat(r.reason()).isEqualTo("ambiguous");
        assertThat(r.question().options()).hasSize(3);
    }

    @Test
    void assistModeTurnsTheAnswerIntoASuggestedTriage() {
        settings.put(AuditedSettingsService.MODES, Map.of("vpn_access", Mode.ASSIST, "laptop_performance", Mode.AUTO), "test");
        classifyAs(Fixtures.vpnAmbiguous());
        AnalyzeResponse r = analyze(ANANYA, "vpn issue");
        assertThat(r.decision()).isEqualTo(DecisionType.TRIAGE);
        assertThat(r.reason()).isEqualTo("assist");
    }

    @Test
    void controlArmIsUntouched() {
        classifyAs(Fixtures.vpnAmbiguous());
        assertThat(analyze(LARS, "vpn issue").decision()).isEqualTo(DecisionType.LEGACY);
    }

    @Test
    void creationAgreesWithTheAnalysisSoNoAnswerIsNeeded() {
        classifyAs(Fixtures.vpnAmbiguous());
        AnalyzeResponse r = analyze(ANANYA, "vpn issue");
        var t = tickets.create(person(ANANYA), new CreateTicketRequest("vpn issue", null, null,
                Map.of("vpn_profile", "Corporate (standard)", "business_reason", "Remote work"), r.analysisId()), null).ticket();
        assertThat(t.intent()).isEqualTo("vpn_new_access");
        assertThat(t.routingDecision()).isEqualTo("auto");
        assertThat(t.prediction()).containsEntry("reason", "diagnostics_disambiguated");
    }
}
