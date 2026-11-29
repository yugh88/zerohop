package io.zerohop.triage.workflow;

import static org.assertj.core.api.Assertions.assertThat;

import io.zerohop.triage.routing.Arm;
import io.zerohop.triage.workflow.QueueOrder.Item;
import io.zerohop.triage.workflow.QueueOrder.Policy;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import org.junit.jupiter.api.Test;

class QueueOrderTest {
    static final Instant NOW = Instant.parse("2026-11-28T12:00:00Z");
    static final Duration GUARD = Duration.ofHours(8);

    static Item t(long id, double ageH, double workH) {
        return new Item(id, Arm.TREATMENT, 3, NOW.minus(Duration.ofMinutes((long) (ageH * 60))), workH);
    }

    static Item c(long id, double ageH, double workH) {
        return new Item(id, Arm.CONTROL, 3, NOW.minus(Duration.ofMinutes((long) (ageH * 60))), workH);
    }

    static List<Long> ids(List<Item> items) {
        return items.stream().map(Item::id).toList();
    }

    @Test
    void sizeBeatsAge() {
        assertThat(ids(QueueOrder.dispatch(List.of(t(1, 3, 5.0), t(2, 2, 2.0), t(3, 1, 0.5)), Policy.SIZE_AWARE, GUARD, NOW)))
                .containsExactly(3L, 2L, 1L);
    }

    @Test
    void guardBeatsSize() {
        // ticket 1 has waited 9 h (> 8 h guard): it goes first even though it is the biggest job
        assertThat(ids(QueueOrder.dispatch(List.of(t(1, 9, 5.0), t(2, 2, 0.5)), Policy.SIZE_AWARE, GUARD, NOW))).containsExactly(1L, 2L);
        // several over the guard: oldest first
        assertThat(ids(QueueOrder.dispatch(List.of(t(1, 9, 0.5), t(2, 12, 5.0), t(3, 1, 0.5)), Policy.SIZE_AWARE, GUARD, NOW)))
                .containsExactly(2L, 1L, 3L);
    }

    @Test
    void equalSizeTiesGoToTheOldest() {
        assertThat(ids(QueueOrder.dispatch(List.of(t(1, 1, 2.0), t(2, 3, 2.0), t(3, 2, 2.0)), Policy.SIZE_AWARE, GUARD, NOW)))
                .containsExactly(2L, 3L, 1L);
    }

    @Test
    void fifoPolicyIsOldestFirst() {
        assertThat(ids(QueueOrder.dispatch(List.of(t(1, 1, 0.5), t(2, 3, 5.0), t(3, 2, 2.0)), Policy.FIFO, GUARD, NOW)))
                .containsExactly(2L, 3L, 1L);
    }

    @Test
    void priorityOneStillComesFirst() {
        Item security = new Item(9, Arm.TREATMENT, 1, NOW.minus(Duration.ofMinutes(5)), 5.0);
        assertThat(ids(QueueOrder.dispatch(List.of(t(1, 3, 0.5), security), Policy.SIZE_AWARE, GUARD, NOW)).get(0)).isEqualTo(9L);
    }

    @Test
    void controlKeepsFifoOrderAndItsSlotsWhatever_theTreatmentPolicy() {
        // The A/B stays fair: control tickets get exactly the positions they would get under global FIFO.
        Random r = new Random(4);
        List<Item> items = new ArrayList<>();
        for (int i = 0; i < 200; i++) {
            double age = r.nextDouble() * 12;
            double work = new double[]{0.5, 1.0, 2.0, 5.0}[r.nextInt(4)];
            items.add(r.nextBoolean() ? t(i, age, work) : c(i, age, work));
        }
        List<Item> fifo = QueueOrder.dispatch(items, Policy.FIFO, GUARD, NOW);
        List<Item> sized = QueueOrder.dispatch(items, Policy.SIZE_AWARE, GUARD, NOW);
        for (int pos = 0; pos < fifo.size(); pos++) {
            boolean controlSlot = fifo.get(pos).arm() == Arm.CONTROL;
            assertThat(sized.get(pos).arm() == Arm.CONTROL).as("slot %d", pos).isEqualTo(controlSlot);
            if (controlSlot) {
                assertThat(sized.get(pos).id()).isEqualTo(fifo.get(pos).id());
            }
        }
        // and treatment work is served smaller-first within its slots (when nothing is over the guard)
        List<Item> young = items.stream().filter(i -> Duration.between(i.createdAt(), NOW).compareTo(GUARD) <= 0).toList();
        List<Double> treatmentWork = QueueOrder.dispatch(young, Policy.SIZE_AWARE, GUARD, NOW).stream()
                .filter(i -> i.arm() == Arm.TREATMENT).map(Item::expectedWorkH).toList();
        assertThat(treatmentWork).isSorted();
    }

    /** The O(n log n) dispatch must match the straightforward O(n^2) definition exactly. */
    static List<Item> reference(List<Item> items, Duration guard, Instant now) {
        List<Item> fifo = new ArrayList<>(items);
        fifo.sort(QueueOrder.FIFO_ORDER);
        List<Item> treatment = new ArrayList<>(fifo.stream().filter(i -> i.arm() == Arm.TREATMENT).toList());
        List<Item> out = new ArrayList<>();
        for (Item slot : fifo) {
            if (slot.arm() != Arm.TREATMENT) {
                out.add(slot);
                continue;
            }
            Item over = null;
            Item small = null;
            for (Item i : treatment) {
                if (i.priority() != slot.priority()) {
                    continue;
                }
                if (Duration.between(i.createdAt(), now).compareTo(guard) > 0) {
                    if (over == null || QueueOrder.FIFO_ORDER.compare(i, over) < 0) {
                        over = i;
                    }
                } else if (small == null || i.expectedWorkH() < small.expectedWorkH()
                        || (i.expectedWorkH() == small.expectedWorkH() && QueueOrder.FIFO_ORDER.compare(i, small) < 0)) {
                    small = i;
                }
            }
            Item pick = over != null ? over : small;
            treatment.remove(pick);
            out.add(pick);
        }
        return out;
    }

    @Test
    void fastDispatchMatchesTheReferenceDefinition() {
        Random r = new Random(11);
        for (int round = 0; round < 50; round++) {
            List<Item> items = new ArrayList<>();
            for (int i = 0; i < 120; i++) {
                double age = r.nextDouble() * 16;
                double work = new double[]{0.5, 1.0, 1.5, 2.0, 5.0}[r.nextInt(5)];
                Arm arm = r.nextBoolean() ? Arm.TREATMENT : Arm.CONTROL;
                int priority = r.nextInt(10) == 0 ? 1 : 3;
                items.add(new Item(i, arm, priority, NOW.minus(Duration.ofMinutes((long) (age * 60))), work));
            }
            assertThat(ids(QueueOrder.dispatch(items, Policy.SIZE_AWARE, GUARD, NOW))).as("round %d", round)
                    .isEqualTo(ids(reference(items, GUARD, NOW)));
        }
    }

    @Test
    void largeQueuesOrderQuickly() {
        Random r = new Random(2);
        List<Item> items = new ArrayList<>();
        for (int i = 0; i < 20_000; i++) {
            items.add(new Item(i, r.nextBoolean() ? Arm.TREATMENT : Arm.CONTROL, 3, NOW.minus(Duration.ofMinutes(r.nextInt(1000))),
                    new double[]{0.5, 2.0, 5.0}[r.nextInt(3)]));
        }
        long t0 = System.nanoTime();
        assertThat(QueueOrder.dispatch(items, Policy.SIZE_AWARE, GUARD, NOW)).hasSize(20_000);
        assertThat((System.nanoTime() - t0) / 1_000_000).as("ms for 20k tickets").isLessThan(500);
    }

    @Test
    void emptyQueue() {
        assertThat(QueueOrder.dispatch(List.of(), Policy.SIZE_AWARE, GUARD, NOW)).isEmpty();
    }
}
