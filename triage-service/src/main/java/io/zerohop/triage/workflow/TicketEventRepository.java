package io.zerohop.triage.workflow;

import java.util.Collection;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface TicketEventRepository extends JpaRepository<TicketEvent, Long> {
    List<TicketEvent> findByTicketIdOrderByAtAscIdAsc(Long ticketId);

    List<TicketEvent> findByTypeAndTicketIdIn(String type, Collection<Long> ticketIds);

    List<TicketEvent> findByType(String type);
}
