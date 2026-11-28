package io.zerohop.triage.approvals;

import java.time.Instant;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ApprovalRepository extends JpaRepository<Approval, Long> {
    List<Approval> findByApproverIdAndStatusOrderByRequestedAtAsc(String approverId, ApprovalStatus status);

    List<Approval> findByApproverIdOrderByRequestedAtDesc(String approverId);

    List<Approval> findByStatus(ApprovalStatus status);

    List<Approval> findByTicketIdOrderByIdDesc(Long ticketId);

    Optional<Approval> findFirstByTicketIdAndStatus(Long ticketId, ApprovalStatus status);

    long countByStatus(ApprovalStatus status);

    long countByApproverIdAndStatus(String approverId, ApprovalStatus status);

    /** Conditional update so concurrent timer runs (several replicas) remind once. */
    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Query("update Approval a set a.remindedAt = :now where a.id = :id and a.remindedAt is null and a.status = :pending")
    int markReminded(@Param("id") long id, @Param("now") Instant now, @Param("pending") ApprovalStatus pending);

    /** Conditional update so concurrent timer runs delegate once. */
    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Query("update Approval a set a.approverId = :to, a.delegatedAt = :now "
            + "where a.id = :id and a.delegatedAt is null and a.escalationLevel = 0 and a.status = :pending")
    int delegate(@Param("id") long id, @Param("to") String to, @Param("now") Instant now, @Param("pending") ApprovalStatus pending);

    /** Conditional update so concurrent timer runs escalate once per level. */
    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Query("update Approval a set a.approverId = :to, a.escalationLevel = a.escalationLevel + 1 "
            + "where a.id = :id and a.escalationLevel = :level and a.status = :pending")
    int escalate(@Param("id") long id, @Param("to") String to, @Param("level") int level, @Param("pending") ApprovalStatus pending);
}
