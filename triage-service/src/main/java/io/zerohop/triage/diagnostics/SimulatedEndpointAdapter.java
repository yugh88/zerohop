package io.zerohop.triage.diagnostics;

import java.util.Map;
import org.springframework.stereotype.Component;

/**
 * Simulated endpoint management: deterministic device health per employee. The demo persona u-emp-6 has a healthy laptop
 * that has not been restarted for 21 days (the "slow laptop -> guided fix + restart advice" story).
 */
@Component
public class SimulatedEndpointAdapter implements EndpointPort {
    static final Map<String, EndpointSnapshot> DEMO_FIXTURES = Map.of(
            "u-emp-6", new EndpointSnapshot(78, 84, 22, 21, 3, 91, 0, "ER-204118"));

    @Override
    public EndpointSnapshot lookup(String employeeId) {
        EndpointSnapshot fixture = DEMO_FIXTURES.get(employeeId);
        if (fixture != null) {
            return fixture;
        }
        int[] b = Hashing.bytes("endpoint", employeeId);
        int thermal = Hashing.range(b, 12, 0, 99) < 10 ? Hashing.range(b, 14, 3, 5) : Hashing.range(b, 14, 0, 1);
        return new EndpointSnapshot(Hashing.range(b, 0, 8, 96), Hashing.range(b, 2, 30, 95), Hashing.range(b, 4, 3, 60),
                Hashing.range(b, 6, 0, 30), Hashing.range(b, 8, 0, 5), Hashing.range(b, 10, 45, 100), thermal,
                "ER-" + (100000 + Hashing.range(b, 16, 0, 899999)));
    }
}
