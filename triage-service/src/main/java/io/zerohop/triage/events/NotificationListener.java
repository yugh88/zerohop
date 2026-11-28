package io.zerohop.triage.events;

import java.util.Set;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

/** In-process stand-in for the Teams/email notification service: logs the events an employee or approver would be told about. */
@Component
public class NotificationListener {
    private static final Logger log = LoggerFactory.getLogger(NotificationListener.class);
    static final Set<String> NOTIFY = Set.of("approval_requested", "approval_reminded", "approval_escalated", "approval_delegated",
            "approval_decided",
            "info_requested", "resolved", "provisioned", "provisioning_failed");

    @EventListener
    public void on(TicketEventPublished e) {
        if (NOTIFY.contains(e.type())) {
            log.info("notify type={} ticketId={} eventId={}", e.type(), e.ticketId(), e.eventId());
        }
    }
}
