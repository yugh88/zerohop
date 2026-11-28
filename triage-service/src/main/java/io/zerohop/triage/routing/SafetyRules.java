package io.zerohop.triage.routing;

import java.util.regex.Pattern;

/** Deterministic overrides evaluated before the model: security incidents are never auto-filed as anything else. */
public final class SafetyRules {
    private static final Pattern SECURITY = Pattern.compile(
            "phishing|malware|ransomware|virus|hacked|compromised|suspicious (email|link)|data (leak|breach)", Pattern.CASE_INSENSITIVE);

    public boolean matches(String text) {
        return text != null && SECURITY.matcher(text).find();
    }
}
