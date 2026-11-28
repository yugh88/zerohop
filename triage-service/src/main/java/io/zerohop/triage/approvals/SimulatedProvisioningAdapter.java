package io.zerohop.triage.approvals;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.stereotype.Component;

/**
 * Simulated provisioning connector. Records grants (idempotent by key) and refuses any call that is not backed by an
 * APPROVED approval for that ticket and action, so the guard holds even if a caller forgets it. Not transactional:
 * a failing external call must not mark the ticket transaction rollback-only (the IAM fallback has to commit).
 */
@Component
public class SimulatedProvisioningAdapter implements ProvisioningPort {
    private final ApprovalRepository approvals;
    private final Map<String, Grant> grants = new ConcurrentHashMap<>();
    private final List<Grant> calls = new ArrayList<>();
    private final AtomicBoolean failNext = new AtomicBoolean(false);

    public SimulatedProvisioningAdapter(ApprovalRepository approvals) {
        this.approvals = approvals;
    }

    @Override
    public synchronized Grant grant(long ticketId, String action, String idempotencyKey) {
        boolean approved = approvals.findByTicketIdOrderByIdDesc(ticketId).stream()
                .anyMatch(a -> a.getStatus() == ApprovalStatus.APPROVED && a.getAction().equals(action));
        if (!approved) {
            throw new ProvisioningRefusedException("No approved approval for ticket " + ticketId + " and action " + action);
        }
        Grant existing = grants.get(idempotencyKey);
        if (existing != null) {
            return existing;
        }
        if (failNext.getAndSet(false)) {
            throw new IllegalStateException("Provisioning API unavailable (simulated)");
        }
        Grant g = new Grant(ticketId, action, idempotencyKey, "PRV-" + (grants.size() + 1));
        grants.put(idempotencyKey, g);
        calls.add(g);
        return g;
    }

    /** Distinct grants actually executed (for tests and the demo). */
    public synchronized List<Grant> executed() {
        return List.copyOf(calls);
    }

    /** Makes the next new grant fail, to exercise the IAM fallback. */
    public void failNextGrant() {
        failNext.set(true);
    }

    public synchronized void reset() {
        grants.clear();
        calls.clear();
        failNext.set(false);
    }
}
