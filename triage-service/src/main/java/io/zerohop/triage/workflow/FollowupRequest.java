package io.zerohop.triage.workflow;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record FollowupRequest(@NotBlank @Size(max = 5000) String text) {
}
