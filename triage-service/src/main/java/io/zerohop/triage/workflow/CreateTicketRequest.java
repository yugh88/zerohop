package io.zerohop.triage.workflow;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import java.util.Map;

/** POST /api/tickets. There is deliberately no "decision" field: the server always decides. */
public record CreateTicketRequest(@NotBlank @Size(max = 5000) String text, @Size(max = 40) String selectedCategory,
                                  @Size(max = 40) String confirmedIntent, Map<String, Object> fields, @Size(max = 36) String analysisId) {
    public CreateTicketRequest {
        fields = fields == null ? Map.of() : fields;
    }
}
