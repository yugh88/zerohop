package io.zerohop.triage.workflow;

import io.zerohop.triage.events.EventRecorder;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/** Resolved tickets the employee did not confirm close after 72 h; one-click reopen stays available for 7 days. */
@Component
public class AutoCloseJob {
    private final TicketRepository tickets;
    private final EventRecorder events;
    private final Clock clock;
    private final Duration after;

    public AutoCloseJob(TicketRepository tickets, EventRecorder events, Clock clock, @Value("${zerohop.workflow.auto-close}") Duration after) {
        this.tickets = tickets;
        this.events = events;
        this.clock = clock;
        this.after = after;
    }

    @Scheduled(cron = "${zerohop.workflow.auto-close-cron:0 5 * * * *}")
    public void scheduled() {
        runOnce();
    }

    @Transactional
    public int runOnce() {
        Instant now = clock.instant();
        int closed = 0;
        for (Ticket t : tickets.findByStatusAndResolvedAtBefore(TicketStatus.RESOLVED, now.minus(after).plusMillis(1))) {
            StateMachine.transition(t, TicketStatus.CLOSED);
            t.setClosedAt(now);
            t.setOutcome("auto_closed");
            t.touch(now);
            events.record(t, EventRecorder.SYSTEM, "auto_closed", Map.of("after", after.toString()));
            closed++;
        }
        return closed;
    }
}
