package io.zerohop.triage.approvals;

import io.zerohop.triage.people.CurrentUser;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import java.time.Instant;
import java.util.List;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Notification actions: the signed token is the credential (links from Teams/e-mail work without signing in). */
@RestController
public class ApprovalActionController {
    public record ActRequest(@NotBlank @Size(max = 1000) String token, @Size(max = 2000) String reason) {
    }

    public record Notification(long approvalId, String ref, String message, String approveToken, String denyToken, Instant expiresAt) {
    }

    private final ApprovalActionTokens tokens;
    private final ApprovalService approvals;
    private final ApprovalRepository repo;
    private final CurrentUser currentUser;

    public ApprovalActionController(ApprovalActionTokens tokens, ApprovalService approvals, ApprovalRepository repo, CurrentUser currentUser) {
        this.tokens = tokens;
        this.approvals = approvals;
        this.repo = repo;
        this.currentUser = currentUser;
    }

    @PostMapping("/api/approvals/act")
    @PreAuthorize("permitAll()")
    public ApprovalView act(@Valid @RequestBody ActRequest req) {
        return tokens.redeem(req.token(), req.reason());
    }

    public record PreviewRequest(@NotBlank @Size(max = 1000) String token) {
    }

    /** The approve-from-notification page: what the link will do, without using it. Public: the token is the credential. */
    @PostMapping("/api/approvals/act/preview")
    @PreAuthorize("permitAll()")
    public ApprovalActionTokens.LinkPreview preview(@Valid @RequestBody PreviewRequest req) {
        return tokens.preview(req.token());
    }

    /**
     * What the Teams/e-mail notification would carry, shown in-app in the demo: the newest pending requests first (a
     * notification feed), and action tokens are issued only for the ones returned.
     */
    @GetMapping("/api/approvals/notifications")
    @PreAuthorize("hasRole('approver')")
    public List<Notification> notifications(@RequestParam(defaultValue = "3") int limit) {
        int n = Math.max(1, Math.min(limit, 20));
        return approvals.inbox(currentUser.require(), "pending").stream()
                .sorted(java.util.Comparator.comparing(ApprovalView::requestedAt).thenComparing(ApprovalView::id).reversed())
                .limit(n).map(v -> {
            Approval a = repo.findById(v.id()).orElseThrow();
            var approve = tokens.issue(a, "approve");
            var deny = tokens.issue(a, "deny");
            String what = v.profile() != null ? v.profile() + " VPN" : v.action();
            return new Notification(v.id(), v.ref(), v.requester().name() + " asks for " + what, approve.token(), deny.token(),
                    approve.expiresAt());
        }).toList();
    }
}
