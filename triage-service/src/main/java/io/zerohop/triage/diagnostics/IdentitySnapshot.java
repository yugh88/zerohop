package io.zerohop.triage.diagnostics;

import java.util.List;

/** Read-only identity facts from the directory/IAM (minimum necessary fields). */
public record IdentitySnapshot(boolean active, boolean accountLocked, List<String> vpnGroups, boolean mfaEnrolled, String vpnClientVersion) {
    public IdentitySnapshot {
        vpnGroups = vpnGroups == null ? List.of() : List.copyOf(vpnGroups);
    }
}
