package io.zerohop.triage.diagnostics;

/** Port to endpoint management (read-only). */
public interface EndpointPort {
    EndpointSnapshot lookup(String employeeId);
}
