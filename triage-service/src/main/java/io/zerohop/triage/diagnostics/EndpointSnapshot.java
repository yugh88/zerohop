package io.zerohop.triage.diagnostics;

/** Read-only device health from endpoint management. */
public record EndpointSnapshot(int cpuPct, int memoryPct, int diskFreePct, int uptimeDays, int pendingUpdates, int batteryHealthPct,
                               int thermalShutdowns7d, String assetTag) {
    public EndpointSnapshot(int cpuPct, int memoryPct, int diskFreePct, int uptimeDays, int pendingUpdates, int batteryHealthPct,
                            int thermalShutdowns7d) {
        this(cpuPct, memoryPct, diskFreePct, uptimeDays, pendingUpdates, batteryHealthPct, thermalShutdowns7d, null);
    }
}
