package io.zerohop.triage.workflow;

import io.zerohop.triage.people.Person;
import io.zerohop.triage.taxonomy.Taxonomy;
import java.time.Clock;
import java.time.Duration;
import java.util.ArrayList;
import java.util.EnumSet;
import java.util.List;
import java.util.Set;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/** Who may see a ticket and which actions they may take on it, given its status. The UI shows only these. */
@Component
public class TicketPermissions {
    static final Set<TicketStatus> CANCELLABLE = EnumSet.of(TicketStatus.TRIAGE, TicketStatus.QUEUED, TicketStatus.AWAITING_EMPLOYEE,
            TicketStatus.AWAITING_APPROVAL);
    static final Set<TicketStatus> REROUTABLE = EnumSet.of(TicketStatus.QUEUED, TicketStatus.IN_PROGRESS);
    static final Set<TicketStatus> TERMINAL = EnumSet.of(TicketStatus.CLOSED, TicketStatus.SELF_RESOLVED, TicketStatus.CANCELLED);

    private final Taxonomy taxonomy;
    private final Clock clock;
    private final Duration reopenWindow;

    public TicketPermissions(Taxonomy taxonomy, Clock clock, @Value("${zerohop.workflow.reopen-window}") Duration reopenWindow) {
        this.taxonomy = taxonomy;
        this.clock = clock;
        this.reopenWindow = reopenWindow;
    }

    public boolean canView(Ticket t, Person p) {
        return isRequester(t, p) || p.isAgentOf(t.getTeam()) || p.hasRole(Person.ADMIN);
    }

    public boolean allowed(TicketAction action, Ticket t, Person p) {
        return hasRoleFor(action, t, p) && statusAllows(action, t);
    }

    /** Is this person the kind of actor the action is for (requester, team agent, assignee, triage agent)? */
    public boolean hasRoleFor(TicketAction action, Ticket t, Person p) {
        boolean requester = isRequester(t, p);
        boolean teamAgent = p.isAgentOf(t.getTeam());
        boolean assignee = p.getId().equals(t.getAssigneeId());
        boolean triageAgent = p.isAgentOf(taxonomy.routing().triageTeam());
        return switch (action) {
            case CLAIM, REROUTE -> teamAgent;
            case REQUEST_INFO -> teamAgent && assignee;
            case REPLY, CONFIRM, REOPEN, CANCEL -> requester;
            case COMMENT -> requester || teamAgent;
            case TRIAGE -> triageAgent;
            case RESOLVE -> (teamAgent && assignee) || (triageAgent && t.getStatus() == TicketStatus.TRIAGE);
        };
    }

    /** Does the ticket's current status allow the action? */
    public boolean statusAllows(TicketAction action, Ticket t) {
        TicketStatus s = t.getStatus();
        return switch (action) {
            case CLAIM -> s == TicketStatus.QUEUED;
            case REQUEST_INFO -> s == TicketStatus.IN_PROGRESS;
            case REPLY -> s == TicketStatus.AWAITING_EMPLOYEE;
            case COMMENT -> !TERMINAL.contains(s);
            case TRIAGE -> s == TicketStatus.TRIAGE;
            case REROUTE -> REROUTABLE.contains(s);
            case RESOLVE -> REROUTABLE.contains(s) || s == TicketStatus.TRIAGE;
            case CONFIRM -> s == TicketStatus.RESOLVED;
            case REOPEN -> withinReopenWindow(t);
            case CANCEL -> CANCELLABLE.contains(s);
        };
    }

    public List<String> allowedActions(Ticket t, Person p) {
        List<String> out = new ArrayList<>();
        for (TicketAction a : TicketAction.values()) {
            if (allowed(a, t, p)) {
                out.add(a.path());
            }
        }
        return out;
    }

    boolean withinReopenWindow(Ticket t) {
        boolean reopenable = t.getStatus() == TicketStatus.RESOLVED || t.getStatus() == TicketStatus.CLOSED;
        return reopenable && t.getResolvedAt() != null && !t.getResolvedAt().plus(reopenWindow).isBefore(clock.instant());
    }

    private static boolean isRequester(Ticket t, Person p) {
        return t.getRequesterId().equals(p.getId());
    }
}
