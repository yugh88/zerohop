package io.zerohop.triage.approvals;

import static io.zerohop.triage.support.TestData.ANANYA;
import static io.zerohop.triage.support.TestData.ERIK;
import static io.zerohop.triage.support.TestData.KARIN;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.zerohop.triage.common.ApiException;
import io.zerohop.triage.support.Fixtures;
import io.zerohop.triage.support.ServiceTestBase;
import io.zerohop.triage.workflow.CreateTicketRequest;
import io.zerohop.triage.workflow.TicketService;
import io.zerohop.triage.workflow.TicketStatus;
import java.time.Duration;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpStatus;

class ApprovalActionTokensTest extends ServiceTestBase {
    @Autowired
    ApprovalActionTokens tokens;
    @Autowired
    ApprovalRepository repo;
    @Autowired
    TicketService tickets;
    @Autowired
    ApprovalTimers timers;
    @Autowired
    SimulatedProvisioningAdapter provisioning;

    Approval approval;
    long ticketId;

    @BeforeEach
    void request() {
        provisioning.reset();
        classifyAs(Fixtures.vpnNewAccess());
        var t = tickets.create(person(ANANYA), new CreateTicketRequest("I need VPN access", null, null,
                Map.of("vpn_profile", "Corporate (standard)", "business_reason", "Remote work"), null), null).ticket();
        ticketId = t.id();
        approval = repo.findById(t.approval().id()).orElseThrow();
    }

    static HttpStatus status(Throwable e) {
        return ((ApiException) e).status();
    }

    @Test
    void validApproveTokenApprovesOnceAndProvisions() {
        String token = tokens.issue(approval, "approve").token();
        ApprovalView v = tokens.redeem(token, null);
        assertThat(v.status()).isEqualTo("approved");
        assertThat(v.ticketStatus()).isEqualTo("resolved");
        assertThat(provisioning.executed()).hasSize(1);
        assertThatThrownBy(() -> tokens.redeem(token, null)).satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.CONFLICT));
        assertThat(provisioning.executed()).hasSize(1);
    }

    @Test
    void previewShowsTheRequestWithoutUsingTheLink() {
        String token = tokens.issue(approval, "approve").token();
        ApprovalActionTokens.LinkPreview p = tokens.preview(token);
        assertThat(p.decision()).isEqualTo("approve");
        assertThat(p.approval().requester().name()).isEqualTo("Ananya Iyer");
        assertThat(p.approval().profile()).isEqualTo("Corporate (standard)");
        assertThat(provisioning.executed()).isEmpty();
        assertThat(tokens.preview(token).approval().status()).isEqualTo("pending"); // still usable
        tokens.redeem(token, null);
        assertThatThrownBy(() -> tokens.preview(token)).satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.CONFLICT));
        String other = tokens.issue(approval, "deny").token();
        assertThatThrownBy(() -> tokens.preview(other)).satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.CONFLICT));
        assertThatThrownBy(() -> tokens.preview(token.substring(0, token.length() - 2) + "xx"))
                .satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.UNAUTHORIZED));
        String late = tokens.issue(approval, "approve").token();
        clock.advance(Duration.ofHours(24).plusSeconds(1));
        assertThatThrownBy(() -> tokens.preview(late)).satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.GONE));
    }

    @Test
    void expiredTokenIsGone() {
        String token = tokens.issue(approval, "approve").token();
        clock.advance(Duration.ofHours(24).plusSeconds(1));
        assertThatThrownBy(() -> tokens.redeem(token, null)).satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.GONE));
    }

    @Test
    void tamperedTokenIsRejected() {
        String token = tokens.issue(approval, "deny").token();
        String[] parts = token.split("\\.");
        String payload = new String(java.util.Base64.getUrlDecoder().decode(parts[0])).replace(".deny.", ".approve.");
        String forged = java.util.Base64.getUrlEncoder().withoutPadding().encodeToString(payload.getBytes()) + "." + parts[1];
        assertThatThrownBy(() -> tokens.redeem(forged, null)).satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.UNAUTHORIZED));
        assertThatThrownBy(() -> tokens.redeem("garbage", null)).satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.UNAUTHORIZED));
        assertThat(repo.findById(approval.getId()).orElseThrow().getStatus()).isEqualTo(ApprovalStatus.PENDING);
    }

    @Test
    void tokenForAnotherApproverIsForbidden() {
        String eriksToken = tokens.issue(approval, "approve").token();
        jdbc.update("update approvals set approver_id = ? where id = ?", KARIN, approval.getId()); // moved on (escalated)
        assertThatThrownBy(() -> tokens.redeem(eriksToken, null)).satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.FORBIDDEN));
    }

    @Test
    void separationOfDutiesIsStillEnforced() {
        String token = tokens.issue(approval, "approve").token();
        jdbc.update("update tickets set assignee_id = ? where id = ?", ERIK, ticketId); // the approver also works the ticket
        assertThatThrownBy(() -> tokens.redeem(token, null)).satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.FORBIDDEN));
        assertThat(provisioning.executed()).isEmpty();
    }

    @Test
    void denyNeedsAReasonAndAFailedAttemptDoesNotUseUpTheLink() {
        String token = tokens.issue(approval, "deny").token();
        assertThatThrownBy(() -> tokens.redeem(token, null)).satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.BAD_REQUEST));
        ApprovalView v = tokens.redeem(token, "Use the partner VPN instead");
        assertThat(v.status()).isEqualTo("denied");
        assertThat(tickets.get(ticketId, person(ANANYA)).status()).isEqualTo(TicketStatus.RESOLVED);
    }

    @Test
    void after12HoursTheNamedDelegateTakesOver() {
        jdbc.update("update people set delegate_id = ? where id = ?", KARIN, ERIK);
        clock.advance(Duration.ofHours(11).plusMinutes(59));
        assertThat(timers.runOnce().delegated()).isZero();
        clock.advance(Duration.ofMinutes(1));
        assertThat(timers.runOnce().delegated()).isEqualTo(1);
        assertThat(timers.runOnce().delegated()).isZero(); // once
        Approval a = repo.findById(approval.getId()).orElseThrow();
        assertThat(a.getApproverId()).isEqualTo(KARIN);
        assertThat(a.getDelegatedAt()).isNotNull();
        assertThat(count("select count(*) from ticket_events where type = 'approval_delegated'")).isEqualTo(1);
        // Erik's old link no longer works; Karin's does
        assertThatThrownBy(() -> tokens.redeem(tokens.issue(approval, "approve").token(), null))
                .satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.FORBIDDEN));
        assertThat(tokens.redeem(tokens.issue(a, "approve").token(), null).status()).isEqualTo("approved");
    }
}
