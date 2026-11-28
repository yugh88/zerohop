package io.zerohop.triage.approvals;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record DecisionRequest(@NotBlank @Pattern(regexp = "approve|deny", message = "must be approve or deny") String decision,
                              @Size(max = 2000) String reason) {
}
