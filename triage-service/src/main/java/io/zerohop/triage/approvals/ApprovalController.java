package io.zerohop.triage.approvals;

import io.zerohop.triage.people.CurrentUser;
import jakarta.validation.Valid;
import java.util.List;
import java.util.Map;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/approvals")
@PreAuthorize("hasRole('approver')")
public class ApprovalController {
    private final ApprovalService approvals;
    private final CurrentUser currentUser;

    public ApprovalController(ApprovalService approvals, CurrentUser currentUser) {
        this.approvals = approvals;
        this.currentUser = currentUser;
    }

    @GetMapping
    public List<ApprovalView> inbox(@RequestParam(defaultValue = "pending") String status) {
        return approvals.inbox(currentUser.require(), status);
    }

    @GetMapping("/count")
    public Map<String, Long> count() {
        return Map.of("pending", approvals.pendingCount(currentUser.require()));
    }

    @PostMapping("/{id}/decision")
    public ApprovalView decide(@PathVariable long id, @Valid @RequestBody DecisionRequest req) {
        return approvals.decide(id, req, currentUser.require());
    }
}
