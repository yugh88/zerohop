package io.zerohop.triage.approvals;

import java.util.List;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties("zerohop.approvals")
public record ApprovalProperties(List<RestrictedProfile> restrictedProfiles) {
    public record RestrictedProfile(String profile, String titlePattern) {
    }

    public ApprovalProperties {
        restrictedProfiles = restrictedProfiles == null ? List.of() : List.copyOf(restrictedProfiles);
    }
}
