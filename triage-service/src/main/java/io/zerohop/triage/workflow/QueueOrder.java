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
        // Slot owners are fixed by FIFO; control slots are filled in FIFO order, treatment slots by the size-aware pick.
        List<Item> treatment = new ArrayList<>(fifo.stream().filter(i -> i.arm() == Arm.TREATMENT).toList());
        List<Item> out = new ArrayList<>(fifo.size());
        for (Item slot : fifo) {
            if (slot.arm() == Arm.TREATMENT) {
                Item pick = pickSizeAware(treatment, slot.priority(), guard, now);
                treatment.remove(pick);
                out.add(pick);
            } else {
                out.add(slot);
            }
        }
        return out;
    }

    private static Item pickSizeAware(List<Item> treatment, int priority, Duration guard, Instant now) {
        Item overGuard = null;
        Item smallest = null;
        for (Item i : treatment) {
            if (i.priority() != priority) {
                continue;
            }
            if (Duration.between(i.createdAt(), now).compareTo(guard) > 0) {
                if (overGuard == null || FIFO_ORDER.compare(i, overGuard) < 0) {
                    overGuard = i;
                }
            } else if (smallest == null || i.expectedWorkH() < smallest.expectedWorkH()
                    || (i.expectedWorkH() == smallest.expectedWorkH() && FIFO_ORDER.compare(i, smallest) < 0)) {
                smallest = i;
            }
        }
        return overGuard != null ? overGuard : smallest;
    }
}
