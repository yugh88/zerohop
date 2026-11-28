package io.zerohop.triage.intake;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record AnalyzeRequest(@NotBlank @Size(max = 5000) String text, @Size(max = 40) String selectedCategory) {
}
