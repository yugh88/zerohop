package io.zerohop.triage.intake;

import io.zerohop.triage.people.CurrentUser;
import io.zerohop.triage.workflow.TicketView;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/intake")
@PreAuthorize("hasRole('employee')")
public class IntakeController {
    private final IntakeService intake;
    private final CurrentUser currentUser;

    public IntakeController(IntakeService intake, CurrentUser currentUser) {
        this.intake = intake;
        this.currentUser = currentUser;
    }

    @PostMapping("/analyze")
    public AnalyzeResponse analyze(@Valid @RequestBody AnalyzeRequest req) {
        return intake.analyze(currentUser.require(), req);
    }

    @PostMapping("/self-resolved")
    @ResponseStatus(HttpStatus.CREATED)
    public TicketView selfResolved(@Valid @RequestBody SelfResolvedRequest req) {
        return intake.selfResolved(currentUser.require(), req);
    }
}
