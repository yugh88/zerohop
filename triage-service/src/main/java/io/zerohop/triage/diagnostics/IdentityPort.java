package io.zerohop.triage.diagnostics;

/** Port to the directory / IAM API (read-only). */
public interface IdentityPort {
    IdentitySnapshot lookup(String employeeId);

    /** VPN group a profile grants, e.g. "Engineering lab" -> "vpn-engineering-lab". */
    static String vpnGroupFor(String profile) {
        String slug = profile == null ? "corporate" : profile.toLowerCase().replaceAll("\\(.*?\\)", "").trim()
                .replaceAll("[^a-z0-9]+", "-").replaceAll("(^-|-$)", "");
        return "vpn-" + slug;
    }
}
