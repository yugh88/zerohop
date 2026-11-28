package io.zerohop.triage.diagnostics;

/** Read-only device health from endpoint management. */
public record EndpointSnapshot(int cpuPct, int memoryPct, int diskFreePct, int uptimeDays, int pendingUpdates, int batteryHealthPct,
                               int thermalShutdowns7d) {
}
