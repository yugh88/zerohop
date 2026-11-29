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

    List<Ticket> findByTeamAndStatusIn(String team, Collection<TicketStatus> statuses);

    long countByTeamAndResolvedAtAfter(String team, Instant after);

    /** Atomic claim: succeeds for exactly one caller (status and version must still match). */
    @org.springframework.data.jpa.repository.Modifying(flushAutomatically = true, clearAutomatically = true)
    @Query("update Ticket t set t.status = :inProgress, t.assigneeId = :agent, t.version = t.version + 1, t.updatedAt = :now, "
            + "t.firstAssignedAt = coalesce(t.firstAssignedAt, :now) where t.id = :id and t.version = :version and t.status = :queued")
    int claimIfUnchanged(@Param("id") long id, @Param("version") int version, @Param("agent") String agent, @Param("now") Instant now,
                         @Param("queued") TicketStatus queued, @Param("inProgress") TicketStatus inProgress);

    @Query("select t from Ticket t where t.category in :categories or t.selectedCategory in :categories")
    List<Ticket> findPilotPopulation(@Param("categories") Collection<String> categories);
}
