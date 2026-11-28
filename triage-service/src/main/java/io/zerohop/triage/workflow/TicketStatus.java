package io.zerohop.triage.workflow;

import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonValue;
import java.util.Locale;
import java.util.Set;

public enum TicketStatus {
    TRIAGE, QUEUED, IN_PROGRESS, AWAITING_EMPLOYEE, AWAITING_APPROVAL, FULFILLING, RESOLVED, CLOSED, SELF_RESOLVED, CANCELLED;

    public static final Set<TicketStatus> OPEN = Set.of(TRIAGE, QUEUED, IN_PROGRESS, AWAITING_EMPLOYEE, AWAITING_APPROVAL, FULFILLING);

    @JsonValue
    public String db() {
        return name().toLowerCase(Locale.ROOT);
    }

    @JsonCreator
    public static TicketStatus fromDb(String value) {
        return valueOf(value.toUpperCase(Locale.ROOT));
    }

    public boolean isOpen() {
        return OPEN.contains(this);
    }
}
