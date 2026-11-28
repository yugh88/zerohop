package io.zerohop.triage.approvals;

import com.fasterxml.jackson.annotation.JsonValue;
import java.util.Locale;

public enum ApprovalStatus {
    PENDING, APPROVED, DENIED, CANCELLED;

    @JsonValue
    public String db() {
        return name().toLowerCase(Locale.ROOT);
    }

    public static ApprovalStatus fromDb(String value) {
        return valueOf(value.toUpperCase(Locale.ROOT));
    }
}
