package io.zerohop.triage.approvals;

import io.zerohop.triage.common.ApiException;
import io.zerohop.triage.people.Directory;
import io.zerohop.triage.people.Person;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Map;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Approve/deny straight from a Teams or e-mail notification: a single-use action token, HMAC-SHA256 over
 * approvalId, approverId, decision, expiry and a nonce. Redeeming re-runs every server-side check (current approver,
 * separation of duties, still pending, deny needs a reason). Tokens are minted when a notification is shown or sent and
 * are never logged or put on the event stream.
 */
@Service
public class ApprovalActionTokens {
    public record Issued(String token, Instant expiresAt) {
    }

    private record Claims(long approvalId, String approverId, String decision, Instant expiresAt) {
    }

    private static final Base64.Encoder B64 = Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder B64D = Base64.getUrlDecoder();
    private final SecureRandom random = new SecureRandom();

    private final byte[] secret;
    private final Duration ttl;
    private final ApprovalService approvals;
    private final ApprovalRepository repo;
    private final Directory directory;
    private final JdbcTemplate jdbc;
    private final Clock clock;

    public ApprovalActionTokens(@Value("${zerohop.approvals.action-secret}") String secret, @Value("${zerohop.approvals.action-ttl}") Duration ttl,
                                ApprovalService approvals, ApprovalRepository repo, Directory directory, JdbcTemplate jdbc, Clock clock) {
        this.secret = secret.getBytes(StandardCharsets.UTF_8);
        this.ttl = ttl;
        this.approvals = approvals;
        this.repo = repo;
        this.directory = directory;
        this.jdbc = jdbc;
        this.clock = clock;
    }

    public Issued issue(Approval a, String decision) {
        Instant expires = clock.instant().plus(ttl);
        byte[] nonce = new byte[12];
        random.nextBytes(nonce);
        String payload = a.getId() + "." + a.getApproverId() + "." + decision + "." + expires.getEpochSecond() + "." + B64.encodeToString(nonce);
        return new Issued(B64.encodeToString(payload.getBytes(StandardCharsets.UTF_8)) + "." + B64.encodeToString(mac(payload)), expires);
    }

    /** What a signed link shows before anyone acts: the decision it carries and the request. */
    public record LinkPreview(String decision, ApprovalView approval) {
    }

    /**
     * Read-only check of a link (the approve-from-notification page): the same checks as {@link #redeem}, plus "still
     * pending", but nothing is consumed or decided.
     */
    @Transactional(readOnly = true)
    public LinkPreview preview(String token) {
        Claims c = verify(token);
        Approval a = usable(c, sha256(token));
        if (a.getStatus() != ApprovalStatus.PENDING) {
            throw ApiException.conflict("This request was already decided");
        }
        return new LinkPreview(c.decision(), approvals.viewOf(a));
    }

    /** Redeems a token once. 401 tampered, 410 expired, 409 already used or no longer pending, 403 not the current approver / SoD. */
    @Transactional
    public ApprovalView redeem(String token, String reason) {
        Claims c = verify(token);
        String hash = sha256(token);
        Approval a = usable(c, hash);
        Person approver = directory.find(c.approverId()).orElseThrow(() -> ApiException.forbidden("Unknown approver"));
        // Consumed in the same transaction as the decision: a failed decision (e.g. deny without reason) keeps the link usable.
        jdbc.update("insert into approval_action_tokens(token_hash, approval_id, used_at) values (?,?,?)", hash, a.getId(),
                java.sql.Timestamp.from(clock.instant()));
        return approvals.decide(a.getId(), new DecisionRequest(c.decision(), reason), approver);
    }

    /** Not expired (410), not used (409), and still addressed to the approver it was issued to (403). */
    private Approval usable(Claims c, String hash) {
        if (!c.expiresAt().isAfter(clock.instant())) {
            throw new ApiException(HttpStatus.GONE, "Expired", "This link has expired; open the approval in ZeroHop", null);
        }
        Integer used = jdbc.queryForObject("select count(*) from approval_action_tokens where token_hash = ?", Integer.class, hash);
        if (used != null && used > 0) {
            throw ApiException.conflict("This link was already used");
        }
        Approval a = repo.findById(c.approvalId()).orElseThrow(() -> ApiException.notFound("Approval " + c.approvalId()));
        if (!a.getApproverId().equals(c.approverId())) {
            throw ApiException.forbidden("This request has moved to another approver");
        }
        return a;
    }

    private Claims verify(String token) {
        try {
            String[] parts = token.split("\\.");
            if (parts.length != 2) {
                throw invalid();
            }
            String payload = new String(B64D.decode(parts[0]), StandardCharsets.UTF_8);
            if (!MessageDigest.isEqual(mac(payload), B64D.decode(parts[1]))) {
                throw invalid();
            }
            String[] f = payload.split("\\.");
            if (f.length != 5 || !(f[2].equals("approve") || f[2].equals("deny"))) {
                throw invalid();
            }
            return new Claims(Long.parseLong(f[0]), f[1], f[2], Instant.ofEpochSecond(Long.parseLong(f[3])));
        } catch (IllegalArgumentException e) {
            throw invalid();
        }
    }

    private static ApiException invalid() {
        return new ApiException(HttpStatus.UNAUTHORIZED, "Invalid link", "This approval link is not valid", Map.of());
    }

    private byte[] mac(String payload) {
        try {
            Mac m = Mac.getInstance("HmacSHA256");
            m.init(new SecretKeySpec(secret, "HmacSHA256"));
            return m.doFinal(payload.getBytes(StandardCharsets.UTF_8));
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(e);
        }
    }

    private static String sha256(String s) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(s.getBytes(StandardCharsets.UTF_8)));
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(e);
        }
    }
}
