package io.zerohop.triage.workflow;

import java.time.Instant;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface TicketRepository extends JpaRepository<Ticket, Long>, JpaSpecificationExecutor<Ticket> {
    Optional<Ticket> findByIdempotencyKey(String key);

    List<Ticket> findTop20ByRequesterIdAndCreatedAtAfterAndStatusInOrderByCreatedAtDesc(String requesterId, Instant after,
                                                                                       Collection<TicketStatus> statuses);

    List<Ticket> findByStatusAndResolvedAtBefore(TicketStatus status, Instant before);

    @Query("select t.assigneeId, count(t) from Ticket t where t.team = :team and t.assigneeId is not null "
            + "and t.status in :statuses group by t.assigneeId")
    List<Object[]> loadByAssignee(@Param("team") String team, @Param("statuses") Collection<TicketStatus> statuses);

    @Query("select t from Ticket t where t.category in :categories or t.selectedCategory in :categories")
    List<Ticket> findPilotPopulation(@Param("categories") Collection<String> categories);
}
