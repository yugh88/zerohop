package io.zerohop.triage.diagnostics;

import org.springframework.stereotype.Component;

/** Simulated endpoint management: deterministic device health per employee. */
@Component
public class SimulatedEndpointAdapter implements EndpointPort {
    @Override
    public EndpointSnapshot lookup(String employeeId) {
        int[] b = Hashing.bytes("endpoint", employeeId);
        int thermal = Hashing.range(b, 12, 0, 99) < 10 ? Hashing.range(b, 14, 3, 5) : Hashing.range(b, 14, 0, 1);
        return new EndpointSnapshot(Hashing.range(b, 0, 8, 96), Hashing.range(b, 2, 30, 95), Hashing.range(b, 4, 3, 60),
                Hashing.range(b, 6, 0, 30), Hashing.range(b, 8, 0, 5), Hashing.range(b, 10, 45, 100), thermal);
    }
}
