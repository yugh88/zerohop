package io.zerohop.triage.taxonomy;

/** Teams and category the routing rules need by role, read from taxonomy.json (never hard-coded). */
public record RoutingTeams(String triageTeam, String securityTeam, String fallbackCategory, String provisioningFallbackTeam) {
}
