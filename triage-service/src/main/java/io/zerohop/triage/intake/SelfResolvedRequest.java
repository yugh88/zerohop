package io.zerohop.triage.intake;

import jakarta.validation.constraints.NotBlank;

public record SelfResolvedRequest(@NotBlank String analysisId, @NotBlank String articleId) {
}
