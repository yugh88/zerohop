package io.zerohop.triage.routing;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.zerohop.triage.ml.dto.Classification;
import io.zerohop.triage.ml.dto.ScoredIntent;
import io.zerohop.triage.taxonomy.Taxonomy;
import io.zerohop.triage.taxonomy.TaxonomyLoader;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.stream.Stream;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.EnumSource;
import org.junit.jupiter.params.provider.MethodSource;

/** Every branch of docs/08 section 4.3. */
class DecisionPolicyTest {
    static final Taxonomy TAX = TaxonomyLoader.fromClasspath();
    static final String VPN = "vpn_access";
    static final String LAPTOP = "laptop_performance";
    final DecisionPolicy policy = new DecisionPolicy();

    static Classification c(String intent, double confidence, double threshold, int evidence, Object... top) {
        List<ScoredIntent> scored = new ArrayList<>();
        scored.add(new ScoredIntent(intent, confidence));
        for (int i = 0; i < top.length; i += 2) {
            scored.add(new ScoredIntent((String) top[i], (Double) top[i + 1]));
        }
        return new Classification(intent, confidence, threshold, confidence >= threshold, scored, List.of(intent), evidence, List.of(),
                "test-model", 1.0);
    }

    static DecisionInput in(String text, String selected, Arm arm, Classification c) {
        return new DecisionInput(text, selected, arm, Optional.ofNullable(c), autoModes(), false, Map.of(), TAX);
    }

    static Map<String, Mode> autoModes() {
        Map<String, Mode> m = new HashMap<>();
        TAX.pilotCategories().forEach(k -> m.put(k, Mode.AUTO));
        return m;
    }

    static DecisionInput withModes(DecisionInput i, Map<String, Mode> modes) {
        return new DecisionInput(i.text(), i.selectedCategory(), i.arm(), i.classification(), modes, i.killSwitch(), i.thresholdOverrides(),
                i.taxonomy());
    }

    static DecisionInput withOverrides(DecisionInput i, Map<String, Double> overrides) {
        return new DecisionInput(i.text(), i.selectedCategory(), i.arm(), i.classification(), i.modes(), i.killSwitch(), overrides,
                i.taxonomy());
    }

    static DecisionInput withKillSwitch(DecisionInput i) {
        return new DecisionInput(i.text(), i.selectedCategory(), i.arm(), i.classification(), i.modes(), true, i.thresholdOverrides(),
                i.taxonomy());
    }

    static final Classification CONFIDENT_VPN = c("vpn_connectivity", 0.99, 0.85, 4, "vpn_mfa", 0.005, "vpn_new_access", 0.005);

    @Nested
    class Step1SafetyRule {
        @Test
        void securityTextIsRuleRoutedToSecurityTeamWhateverElse() {
            Decision d = policy.decide(withKillSwitch(in("I clicked a phishing link", VPN, Arm.CONTROL, null)));
            assertThat(d.type()).isEqualTo(DecisionType.RULE);
            assertThat(d.team()).isEqualTo(TAX.routing().securityTeam());
            assertThat(d.reason()).isEqualTo("safety_rule");
        }
    }

    @Nested
    class Step2KillSwitchAndControl {
        @Test
        void killSwitchGivesLegacyTeamOfSelectedCategory() {
            Decision d = policy.decide(withKillSwitch(in("vpn down", VPN, Arm.TREATMENT, CONFIDENT_VPN)));
            assertThat(d.type()).isEqualTo(DecisionType.LEGACY);
            assertThat(d.team()).isEqualTo(TAX.legacyTeam(VPN));
            assertThat(d.reason()).isEqualTo("kill_switch");
            assertThat(d.intent()).isNull();
        }

        @Test
        void controlArmIsAlwaysLegacy() {
            Decision d = policy.decide(in("vpn down", LAPTOP, Arm.CONTROL, CONFIDENT_VPN));
            assertThat(d.type()).isEqualTo(DecisionType.LEGACY);
            assertThat(d.team()).isEqualTo(TAX.legacyTeam(LAPTOP));
            assertThat(d.reason()).isEqualTo("control_arm");
        }

        @Test
        void missingSelectedCategoryUsesFallbackCategoryTeam() {
            Decision d = policy.decide(in("vpn down", null, Arm.CONTROL, null));
            assertThat(d.team()).isEqualTo(TAX.legacyTeam(TAX.routing().fallbackCategory()));
        }
    }

    @Nested
    class Step3MlUnavailable {
        @Test
        void noClassificationFallsBackToLegacy() {
            Decision d = policy.decide(in("vpn down", VPN, Arm.TREATMENT, null));
            assertThat(d.type()).isEqualTo(DecisionType.LEGACY);
            assertThat(d.reason()).isEqualTo("ml_unavailable");
            assertThat(d.team()).isEqualTo(TAX.legacyTeam(VPN));
            assertThat(d.inPilot()).isTrue();
        }
    }

    @Nested
    class Step4Scope {
        @Test
        void nonPilotIntentWithNonPilotCategoryIsOutOfScope() {
            Decision d = policy.decide(in("outlook calendar broken", "email_issue", Arm.TREATMENT,
                    c("email_issue", 0.99, 0.56, 4)));
            assertThat(d.type()).isEqualTo(DecisionType.LEGACY);
            assertThat(d.reason()).isEqualTo("out_of_scope");
            assertThat(d.inPilot()).isFalse();
            assertThat(d.team()).isEqualTo(TAX.legacyTeam("email_issue"));
        }

        @Test
        void pilotIntentFiledUnderOtherCategoryIsInPilot() {
            Decision d = policy.decide(in("anyconnect stuck connecting", "other_unclear", Arm.TREATMENT, CONFIDENT_VPN));
            assertThat(d.type()).isEqualTo(DecisionType.AUTO);
            assertThat(d.inPilot()).isTrue();
            assertThat(d.team()).isEqualTo(TAX.intent("vpn_connectivity").team());
        }

        @Test
        void nonPilotIntentUnderPilotCategoryIsInPilotAndUsesThatCategoryMode() {
            Map<String, Mode> modes = autoModes();
            modes.put(VPN, Mode.SHADOW);
            Decision d = policy.decide(withModes(in("locked out", VPN, Arm.TREATMENT, c("password_reset", 0.99, 0.5, 4)), modes));
            assertThat(d.inPilot()).isTrue();
            assertThat(d.reason()).isEqualTo("shadow");
        }
    }

    @Nested
    class Step5Modes {
        @ParameterizedTest
        @EnumSource(value = Mode.class, names = {"LEGACY", "SHADOW"})
        void legacyAndShadowModesRouteTheOldWay(Mode mode) {
            Map<String, Mode> modes = autoModes();
            modes.put(VPN, mode);
            Decision d = policy.decide(withModes(in("vpn down", VPN, Arm.TREATMENT, CONFIDENT_VPN), modes));
            assertThat(d.type()).isEqualTo(DecisionType.LEGACY);
            assertThat(d.reason()).isEqualTo("shadow");
            assertThat(d.team()).isEqualTo(TAX.legacyTeam(VPN));
        }

        @Test
        void modeIsTakenFromThePredictedPilotCategoryNotTheSelectedOne() {
            Map<String, Mode> modes = autoModes();
            modes.put(LAPTOP, Mode.SHADOW);
            Decision d = policy.decide(withModes(in("anyconnect stuck", LAPTOP, Arm.TREATMENT, CONFIDENT_VPN), modes));
            assertThat(d.type()).isEqualTo(DecisionType.AUTO);
        }

        @Test
        void missingModeIsTreatedAsLegacy() {
            Decision d = policy.decide(withModes(in("vpn down", VPN, Arm.TREATMENT, CONFIDENT_VPN), Map.of()));
            assertThat(d.type()).isEqualTo(DecisionType.LEGACY);
        }

        @Test
        void assistModeTurnsAutoIntoSuggestedTriage() {
            Map<String, Mode> modes = autoModes();
            modes.put(VPN, Mode.ASSIST);
            Decision d = policy.decide(withModes(in("vpn down", VPN, Arm.TREATMENT, CONFIDENT_VPN), modes));
            assertThat(d.type()).isEqualTo(DecisionType.TRIAGE);
            assertThat(d.reason()).isEqualTo("assist");
            assertThat(d.team()).isEqualTo(TAX.routing().triageTeam());
            assertThat(d.intent()).isEqualTo("vpn_connectivity");
            assertThat(d.options()).containsExactly("vpn_connectivity");
        }

        @Test
        void assistModeStillAsksWhenAmbiguous() {
            Map<String, Mode> modes = autoModes();
            modes.put(VPN, Mode.ASSIST);
            Decision d = policy.decide(withModes(in("vpn issue", VPN, Arm.TREATMENT, c("vpn_new_access", 0.84, 0.68, 1)), modes));
            assertThat(d.type()).isEqualTo(DecisionType.ASK);
        }
    }

    @Nested
    class Step6Auto {
        @Test
        void confidentWithEnoughEvidenceIsAutoRoutedToTheIntentTeam() {
            Decision d = policy.decide(in("anyconnect stuck on connecting", VPN, Arm.TREATMENT, CONFIDENT_VPN));
            assertThat(d.type()).isEqualTo(DecisionType.AUTO);
            assertThat(d.intent()).isEqualTo("vpn_connectivity");
            assertThat(d.team()).isEqualTo("network_ops");
            assertThat(d.reason()).isEqualTo("confident");
        }

        @Test
        void confidenceExactlyAtThresholdIsAuto() {
            Decision d = policy.decide(in("x", VPN, Arm.TREATMENT, c("vpn_connectivity", 0.85, 0.85, 3)));
            assertThat(d.type()).isEqualTo(DecisionType.AUTO);
        }

        @Test
        void evidenceBelowThreeIsNotAutoEvenIfMlSaysAboveThreshold() {
            Classification weak = c("vpn_connectivity", 0.99, 0.85, 2);
            assertThat(weak.aboveThreshold()).isTrue();
            Decision d = policy.decide(in("vpn broken", VPN, Arm.TREATMENT, weak));
            assertThat(d.type()).isEqualTo(DecisionType.ASK);
        }

        @Test
        void overrideRaisesTheThreshold() {
            Decision d = policy.decide(withOverrides(in("x", VPN, Arm.TREATMENT, CONFIDENT_VPN), Map.of("vpn_connectivity", 0.995)));
            assertThat(d.type()).isEqualTo(DecisionType.ASK);
        }

        @Test
        void overrideBelowFittedThresholdIsIgnored() {
            Classification c = c("vpn_connectivity", 0.80, 0.85, 4);
            Decision d = policy.decide(withOverrides(in("x", VPN, Arm.TREATMENT, c), Map.of("vpn_connectivity", 0.5)));
            assertThat(d.type()).isNotEqualTo(DecisionType.AUTO);
        }
    }

    @Nested
    class Step7Ask {
        @Test
        void ambiguousPilotTextAsksWithTopOptionsAndPilotSiblings() {
            Classification c = c("vpn_new_access", 0.84, 0.68, 1, "vpn_mfa", 0.0876, "vpn_connectivity", 0.0698);
            Decision d = policy.decide(in("vpn issue", VPN, Arm.TREATMENT, c));
            assertThat(d.type()).isEqualTo(DecisionType.ASK);
            assertThat(d.options()).containsExactly("vpn_new_access", "vpn_mfa", "vpn_connectivity");
            assertThat(d.reason()).isEqualTo("ambiguous");
        }

        @Test
        void optionsDropLowProbabilityAddSiblingsDedupAndCapAtFour() {
            Classification c = c("laptop_slow", 0.6, 0.9, 2, "vpn_connectivity", 0.30, "email_issue", 0.04);
            List<String> options = DecisionPolicy.askOptions(c, TAX);
            assertThat(options).containsExactly("laptop_slow", "vpn_connectivity", "laptop_hardware", "laptop_disk");
            assertThat(options).doesNotContain("email_issue").doesNotHaveDuplicates().hasSizeLessThanOrEqualTo(4);
        }

        @Test
        void topThreeAtMostFromTheModel() {
            Classification c = c("password_reset", 0.4, 0.9, 1, "email_issue", 0.3, "travel_expense", 0.2, "finance_access", 0.1);
            assertThat(DecisionPolicy.askOptions(c, TAX)).containsExactly("password_reset", "email_issue", "travel_expense");
        }

        @Test
        void singleOptionWithHighConfidenceIsAuto() {
            Classification c = c("password_reset", 0.93, 0.5, 4, "email_issue", 0.01);
            Decision d = policy.decide(withOverrides(in("locked out", VPN, Arm.TREATMENT, c), Map.of("password_reset", 0.95)));
            assertThat(d.type()).isEqualTo(DecisionType.AUTO);
            assertThat(d.reason()).isEqualTo("single_option");
            assertThat(d.team()).isEqualTo(TAX.intent("password_reset").team());
        }

        @Test
        void singleOptionInAssistModeIsSuggestedTriage() {
            Map<String, Mode> modes = autoModes();
            modes.put(VPN, Mode.ASSIST);
            Classification c = c("password_reset", 0.93, 0.5, 4);
            DecisionInput i = withModes(withOverrides(in("locked out", VPN, Arm.TREATMENT, c), Map.of("password_reset", 0.95)), modes);
            assertThat(policy.decide(i).reason()).isEqualTo("assist");
        }
    }

    @Nested
    class Step8Triage {
        @Test
        void singleLowConfidenceOptionGoesToHumanTriageWithSuggestions() {
            Classification c = c("password_reset", 0.7, 0.9, 1, "email_issue", 0.02);
            Decision d = policy.decide(in("help pls", VPN, Arm.TREATMENT, c));
            assertThat(d.type()).isEqualTo(DecisionType.TRIAGE);
            assertThat(d.team()).isEqualTo(TAX.routing().triageTeam());
            assertThat(d.options()).containsExactly("password_reset", "email_issue");
            assertThat(d.reason()).isEqualTo("low_confidence");
        }
    }

    @Nested
    class Disambiguation {
        final Decision ask = new Decision(DecisionType.ASK, "vpn_new_access", null,
                List.of("vpn_new_access", "vpn_mfa", "vpn_connectivity"), true, "ambiguous");

        @Test
        void employeeChoiceBecomesDisambiguatedToThatIntentsTeam() {
            Decision d = policy.confirm(ask, "vpn_connectivity", TAX);
            assertThat(d.type()).isEqualTo(DecisionType.DISAMBIGUATED);
            assertThat(d.intent()).isEqualTo("vpn_connectivity");
            assertThat(d.team()).isEqualTo("network_ops");
            assertThat(d.reason()).isEqualTo("employee_choice");
        }

        @Test
        void choiceOutsideTheOptionsIsRejected() {
            assertThatThrownBy(() -> policy.confirm(ask, "laptop_slow", TAX)).isInstanceOf(IllegalArgumentException.class);
        }

        @Test
        void onlyAskDecisionsCanBeConfirmed() {
            Decision auto = policy.decide(in("x", VPN, Arm.TREATMENT, CONFIDENT_VPN));
            assertThatThrownBy(() -> policy.confirm(auto, "vpn_connectivity", TAX)).isInstanceOf(IllegalStateException.class);
        }
    }

    static Stream<Arguments> everyOutcome() {
        return Stream.of(
                Arguments.of("phishing mail", VPN, Arm.TREATMENT, CONFIDENT_VPN, DecisionType.RULE),
                Arguments.of("vpn down", VPN, Arm.CONTROL, CONFIDENT_VPN, DecisionType.LEGACY),
                Arguments.of("vpn down", VPN, Arm.TREATMENT, null, DecisionType.LEGACY),
                Arguments.of("vpn down", VPN, Arm.TREATMENT, CONFIDENT_VPN, DecisionType.AUTO),
                Arguments.of("vpn issue", VPN, Arm.TREATMENT, c("vpn_new_access", 0.84, 0.68, 1, "vpn_mfa", 0.09), DecisionType.ASK),
                Arguments.of("help", "other_unclear", Arm.TREATMENT, c("password_reset", 0.5, 0.9, 1), DecisionType.LEGACY),
                Arguments.of("help", VPN, Arm.TREATMENT, c("password_reset", 0.5, 0.9, 1), DecisionType.TRIAGE));
    }

    @ParameterizedTest
    @MethodSource("everyOutcome")
    void decisionTable(String text, String selected, Arm arm, Classification c, DecisionType expected) {
        assertThat(policy.decide(in(text, selected, arm, c)).type()).isEqualTo(expected);
    }

    @Test
    void decisionTypesCoverDocs() {
        assertThat(Arrays.stream(DecisionType.values()).map(Enum::name))
                .containsExactlyInAnyOrder("AUTO", "ASK", "TRIAGE", "LEGACY", "RULE", "DISAMBIGUATED");
    }
}
