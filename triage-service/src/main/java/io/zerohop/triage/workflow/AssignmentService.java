package io.zerohop.triage.workflow;

import io.zerohop.triage.people.Directory;
import io.zerohop.triage.people.Person;
import java.time.Clock;
import java.util.EnumSet;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.springframework.stereotype.Service;

/** Least-loaded agent in the team (assigned QUEUED + IN_PROGRESS tickets), ties broken by id. */
@Service
public class AssignmentService {
    private final TicketRepository tickets;
    private final Directory directory;
    private final Clock clock;

    public AssignmentService(TicketRepository tickets, Directory directory, Clock clock) {
        this.tickets = tickets;
        this.directory = directory;
        this.clock = clock;
    }

    public Optional<String> assign(Ticket t) {
        List<Person> agents = directory.agentsOf(t.getTeam());
        if (agents.isEmpty()) {
            return Optional.empty();
        }
        Map<String, Long> load = new HashMap<>();
        for (Object[] row : tickets.loadByAssignee(t.getTeam(), EnumSet.of(TicketStatus.QUEUED, TicketStatus.IN_PROGRESS))) {
            load.put((String) row[0], ((Number) row[1]).longValue());
        }
        Person chosen = agents.get(0);
        for (Person a : agents) {
            if (load.getOrDefault(a.getId(), 0L) < load.getOrDefault(chosen.getId(), 0L)) {
                chosen = a;
            }
        }
        t.setAssigneeId(chosen.getId());
        if (t.getFirstAssignedAt() == null) {
            t.setFirstAssignedAt(clock.instant());
        }
        return Optional.of(chosen.getId());
    }
}
