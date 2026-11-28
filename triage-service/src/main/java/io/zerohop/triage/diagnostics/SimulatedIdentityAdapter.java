package io.zerohop.triage.diagnostics;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.springframework.stereotype.Component;

/**
 * Simulated IAM for the pilot demo. Hash-based and deterministic: ~5% locked, ~35% without VPN groups, ~92% MFA
 * enrolled. The demo persona u-emp-6 has no VPN group (the "VPN won't connect -> actually needs access" story).
 */
@Component
public class SimulatedIdentityAdapter implements IdentityPort {
    static final Map<String, IdentitySnapshot> DEMO_FIXTURES = Map.of(
            "u-emp-6", new IdentitySnapshot(true, false, List.of(), true, "5.1.4"));

    @Override
    public IdentitySnapshot lookup(String employeeId) {
        IdentitySnapshot fixture = DEMO_FIXTURES.get(employeeId);
        if (fixture != null) {
            return fixture;
        }
        int[] b = Hashing.bytes("identity", employeeId);
        boolean locked = Hashing.range(b, 0, 0, 99) < 5;
        List<String> groups = new ArrayList<>();
        if (Hashing.range(b, 2, 0, 99) >= 35) {
            groups.add(IdentityPort.vpnGroupFor("Corporate (standard)"));
            if (Hashing.range(b, 4, 0, 99) < 30) {
                groups.add(IdentityPort.vpnGroupFor("Engineering lab"));
            }
        }
        boolean mfa = Hashing.range(b, 6, 0, 99) < 92;
        String version = "5.1." + Hashing.range(b, 8, 0, 9);
        return new IdentitySnapshot(true, locked, groups, mfa, version);
    }
}
