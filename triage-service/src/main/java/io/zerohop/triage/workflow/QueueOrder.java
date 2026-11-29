package io.zerohop.triage.workflow;

import io.zerohop.triage.routing.Arm;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

/**
 * Dispatch order for a team queue (pure, no Spring). Priority first (security P1 always leads). Slot owners are the
 * arms in plain FIFO order, so the control arm keeps exactly its FIFO positions and capacity and the A/B stays fair. Inside treatment slots the size-aware policy picks: anything
 * waiting longer than the guard (oldest first), else the smallest expected work, ties by age.
 */
public final class QueueOrder {
    public enum Policy { SIZE_AWARE, FIFO }

    public record Item(long id, Arm arm, int priority, Instant createdAt, double expectedWorkH) {
    }

    static final Comparator<Item> FIFO_ORDER = Comparator.comparingInt(Item::priority).thenComparing(Item::createdAt)
            .thenComparingLong(Item::id);

    private QueueOrder() {
    }

    public static List<Item> dispatch(List<Item> items, Policy policy, Duration guard, Instant now) {
        List<Item> fifo = new ArrayList<>(items);
        fifo.sort(FIFO_ORDER);
        if (policy == Policy.FIFO) {
            return fifo;
        }
        // Treatment pool per priority: over the guard (oldest first) and within it (smallest work, then oldest).
        // Each slot pick is O(log n), so ordering a queue of n tickets is O(n log n).
        java.util.Map<Integer, java.util.TreeSet<Item>> overGuard = new java.util.HashMap<>();
        java.util.Map<Integer, java.util.TreeSet<Item>> bySize = new java.util.HashMap<>();
        Comparator<Item> sizeOrder = Comparator.comparingDouble(Item::expectedWorkH).thenComparing(FIFO_ORDER);
        for (Item i : fifo) {
            if (i.arm() != Arm.TREATMENT) {
                continue;
            }
            boolean over = Duration.between(i.createdAt(), now).compareTo(guard) > 0;
            (over ? overGuard.computeIfAbsent(i.priority(), k -> new java.util.TreeSet<>(FIFO_ORDER))
                    : bySize.computeIfAbsent(i.priority(), k -> new java.util.TreeSet<>(sizeOrder))).add(i);
        }
        List<Item> out = new ArrayList<>(fifo.size());
        for (Item slot : fifo) {
            if (slot.arm() != Arm.TREATMENT) {
                out.add(slot);
                continue;
            }
            java.util.TreeSet<Item> over = overGuard.get(slot.priority());
            Item pick = over != null && !over.isEmpty() ? over.pollFirst() : bySize.get(slot.priority()).pollFirst();
            out.add(pick);
        }
        return out;
    }
}
