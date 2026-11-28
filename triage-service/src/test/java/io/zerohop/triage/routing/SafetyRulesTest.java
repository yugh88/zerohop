package io.zerohop.triage.routing;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class SafetyRulesTest {
    private final SafetyRules rules = new SafetyRules();

    @ParameterizedTest
    @ValueSource(strings = {"I clicked a PHISHING link", "laptop has malware", "Ransomware note on screen", "I think I have a virus",
            "my account was hacked", "Compromised credentials", "got a suspicious email from IT", "Suspicious link in Teams",
            "possible data leak", "customer data breach"})
    void securityWordsMatch(String text) {
        assertThat(rules.matches(text)).isTrue();
    }

    @ParameterizedTest
    @ValueSource(strings = {"VPN won't connect from home", "laptop is slow", "suspicious of the new update", "data export to excel",
            "email not syncing", ""})
    void ordinaryRequestsDoNotMatch(String text) {
        assertThat(rules.matches(text)).isFalse();
    }

    @ParameterizedTest
    @ValueSource(strings = {"x"})
    void nullIsSafe(String ignored) {
        assertThat(rules.matches(null)).isFalse();
    }
}
