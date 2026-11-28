package io.zerohop.triage.diagnostics;

import io.zerohop.triage.taxonomy.DiagnosticRule;
import io.zerohop.triage.taxonomy.Intent;
import io.zerohop.triage.taxonomy.Taxonomy;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.springframework.stereotype.Service;

/**
 * Collects read-only diagnostics for the decided intent and applies its rules (docs/08 section 4.4). The source
 * (identity | endpoint) and the rules (check -> correctTo | recommend) come from the taxonomy; this class only knows
 * how to evaluate each named check.
 */
@Service
public class DiagnosticsService {
    static final String IDENTITY = "identity";
    static final String ENDPOINT = "endpoint";

    static final Map<String, Recommendation> RECOMMENDATIONS = Map.of(
            "mfa_reregistration", new Recommendation("mfa_reregistration", "Re-register MFA (self-service)", "mfa_reregistration"),
            "restart", new Recommendation("restart", "Restart the laptop", null),
            "disk_cleanup", new Recommendation("disk_cleanup", "Run disk clean-up (self-service)", "disk_cleanup"),
            "install_updates", new Recommendation("install_updates", "Install pending updates", null));

    private final IdentityPort identity;
    private final EndpointPort endpoint;
    private final Taxonomy taxonomy;

    public DiagnosticsService(IdentityPort identity, EndpointPort endpoint, Taxonomy taxonomy) {
        this.identity = identity;
        this.endpoint = endpoint;
        this.taxonomy = taxonomy;
    }

    public Optional<DiagnosticsResult> run(String intentKey, String employeeId) {
        Optional<Intent> found = taxonomy.findIntent(intentKey);
        if (found.isEmpty() || found.get().diagnostics() == null) {
            return Optional.empty();
        }
        Intent intent = found.get();
        Map<String, Object> data;
        IdentitySnapshot id = null;
        EndpointSnapshot ep = null;
        switch (intent.diagnostics()) {
            case IDENTITY -> {
                id = identity.lookup(employeeId);
                data = identityData(id);
            }
            case ENDPOINT -> {
                ep = endpoint.lookup(employeeId);
                data = endpointData(ep);
            }
            default -> {
                return Optional.empty();
            }
        }
        List<Finding> findings = new ArrayList<>();
        List<Recommendation> recs = new ArrayList<>();
        RoutingCorrection correction = null;
        for (DiagnosticRule rule : intent.diagnosticRules()) {
            Finding f = id != null ? identityCheck(rule.check(), id) : endpointCheck(rule.check(), ep);
            if (f == null) {
                continue;
            }
            if (findings.stream().noneMatch(x -> x.code().equals(f.code()))) {
                findings.add(f);
            }
            if (rule.correctTo() != null && correction == null) {
                correction = new RoutingCorrection(intent.key(), rule.correctTo(), f.message(), f.evidence());
            }
            if (rule.recommend() != null) {
                Recommendation r = RECOMMENDATIONS.get(rule.recommend());
                if (r == null) {
                    throw new IllegalStateException("Unknown recommendation " + rule.recommend());
                }
                recs.add(r);
            }
        }
        return Optional.of(new DiagnosticsResult(intent.diagnostics(), data, findings, recs, Optional.ofNullable(correction)));
    }

    /** Does the named check hold for this employee? Used to answer the routing question before asking (question rules). */
    public boolean holds(String source, String check, String employeeId) {
        return switch (source) {
            case IDENTITY -> identityCheck(check, identity.lookup(employeeId)) != null;
            case ENDPOINT -> endpointCheck(check, endpoint.lookup(employeeId)) != null;
            default -> throw new IllegalStateException("Unknown diagnostics source " + source);
        };
    }

    static Finding identityCheck(String check, IdentitySnapshot s) {
        return switch (check) {
            case "vpn_entitled_not_locked" -> !s.vpnGroups().isEmpty() && !s.accountLocked()
                    ? new Finding(check, "VPN entitlement present and account not locked", "info", Map.of("vpnGroups", s.vpnGroups())) : null;
            case "account_locked" -> s.accountLocked() ? new Finding(check, "Account locked", "warn", Map.of("accountLocked", true)) : null;
            case "no_vpn_entitlement" -> s.vpnGroups().isEmpty()
                    ? new Finding(check, "No VPN entitlement on account", "warn", Map.of("vpnGroups", List.of())) : null;
            case "no_mfa_method" -> !s.mfaEnrolled()
                    ? new Finding(check, "No MFA method registered", "warn", Map.of("mfaEnrolled", false)) : null;
            default -> throw new IllegalStateException("Unknown identity check " + check);
        };
    }

    static Finding endpointCheck(String check, EndpointSnapshot s) {
        return switch (check) {
            case "hardware_fault_signs" -> s.batteryHealthPct() < 60 || s.thermalShutdowns7d() >= 3
                    ? new Finding(check, "Hardware signs: battery health " + s.batteryHealthPct() + "%, " + s.thermalShutdowns7d()
                    + " thermal shutdowns in 7 days", "warn",
                    Map.of("batteryHealthPct", s.batteryHealthPct(), "thermalShutdowns7d", s.thermalShutdowns7d())) : null;
            case "long_uptime" -> s.uptimeDays() > 14
                    ? new Finding(check, "Not restarted for " + s.uptimeDays() + " days", "info", Map.of("uptimeDays", s.uptimeDays())) : null;
            case "low_disk" -> s.diskFreePct() < 10
                    ? new Finding(check, "Only " + s.diskFreePct() + "% disk free", "warn", Map.of("diskFreePct", s.diskFreePct())) : null;
            case "pending_updates" -> s.pendingUpdates() > 0
                    ? new Finding(check, s.pendingUpdates() + " pending updates", "info", Map.of("pendingUpdates", s.pendingUpdates())) : null;
            default -> throw new IllegalStateException("Unknown endpoint check " + check);
        };
    }

    private static Map<String, Object> identityData(IdentitySnapshot s) {
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("activeEmployee", s.active());
        data.put("accountLocked", s.accountLocked());
        data.put("vpnGroups", s.vpnGroups());
        data.put("mfaEnrolled", s.mfaEnrolled());
        data.put("vpnClientVersion", s.vpnClientVersion());
        return data;
    }

    private static Map<String, Object> endpointData(EndpointSnapshot s) {
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("cpuPct", s.cpuPct());
        data.put("memoryPct", s.memoryPct());
        data.put("diskFreePct", s.diskFreePct());
        data.put("uptimeDays", s.uptimeDays());
        data.put("pendingUpdates", s.pendingUpdates());
        data.put("batteryHealthPct", s.batteryHealthPct());
        data.put("thermalShutdowns7d", s.thermalShutdowns7d());
        if (s.assetTag() != null) {
            data.put("assetTag", s.assetTag());
        }
        return data;
    }
}
