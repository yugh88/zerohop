package io.zerohop.triage.workflow;

import java.util.Arrays;
import java.util.Optional;

/** Actions on POST /api/tickets/{id}/actions/{action} (docs/08 section 5.3). */
public enum TicketAction {
    CLAIM("claim"), REQUEST_INFO("request-info"), REPLY("reply"), COMMENT("comment"), TRIAGE("triage"), REROUTE("reroute"),
    RESOLVE("resolve"), CONFIRM("confirm"), REOPEN("reopen"), CANCEL("cancel");

    private final String path;

    TicketAction(String path) {
        this.path = path;
    }

    public String path() {
        return path;
    }

    public static Optional<TicketAction> fromPath(String path) {
        return Arrays.stream(values()).filter(a -> a.path.equals(path)).findFirst();
    }
}
