package io.zerohop.triage.support;

import io.zerohop.triage.ml.dto.Classification;
import io.zerohop.triage.ml.dto.KbArticle;
import io.zerohop.triage.ml.dto.ScoredIntent;
import io.zerohop.triage.ml.dto.SelfService;
import io.zerohop.triage.ml.dto.Term;
import java.util.ArrayList;
import java.util.List;

public final class Fixtures {
    private Fixtures() {
    }

    public static Classification classification(String intent, double confidence, double threshold, int evidence, Object... others) {
        List<ScoredIntent> top = new ArrayList<>();
        top.add(new ScoredIntent(intent, confidence));
        for (int i = 0; i < others.length; i += 2) {
            top.add(new ScoredIntent((String) others[i], (Double) others[i + 1]));
        }
        return new Classification(intent, confidence, threshold, confidence >= threshold && evidence >= 3, top, List.of(intent), evidence,
                List.of(new Term("anyconnect", 1.2), new Term("connecting", 0.8)), "test-model-1", 1.0);
    }

    public static Classification vpnConnectivity() {
        return classification("vpn_connectivity", 0.99, 0.85, 4, "vpn_mfa", 0.004, "vpn_new_access", 0.003);
    }

    public static Classification vpnAmbiguous() {
        return classification("vpn_new_access", 0.84, 0.68, 1, "vpn_mfa", 0.0876, "vpn_connectivity", 0.0698);
    }

    public static Classification laptopAmbiguous() {
        return classification("laptop_slow", 0.6, 0.9, 2, "laptop_hardware", 0.25, "laptop_disk", 0.1);
    }

    public static Classification unclear() {
        return classification("password_reset", 0.45, 0.5, 1, "email_issue", 0.03);
    }

    public static Classification laptopSlow() {
        return classification("laptop_slow", 0.97, 0.5, 5, "laptop_hardware", 0.02);
    }

    public static Classification vpnNewAccess() {
        return classification("vpn_new_access", 0.98, 0.68, 4, "vpn_connectivity", 0.01);
    }

    public static KbArticle laptopFix() {
        return new KbArticle("KB-201", "laptop_slow", "Laptop slow or freezing", List.of("Restart", "Close tabs", "Run health check"),
                new SelfService("health_check", "Run laptop health check"), 0.8);
    }
}
