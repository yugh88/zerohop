package io.zerohop.triage.approvals;

import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface ApprovalRepository extends JpaRepository<Approval, Long> {
    List<Approval> findByApproverIdAndStatusOrderByRequestedAtAsc(String approverId, ApprovalStatus status);

    List<Approval> findByApproverIdOrderByRequestedAtDesc(String approverId);

    List<Approval> findByStatus(ApprovalStatus status);

    List<Approval> findByTicketIdOrderByIdDesc(Long ticketId);

    Optional<Approval> findFirstByTicketIdAndStatus(Long ticketId, ApprovalStatus status);

    long countByStatus(ApprovalStatus status);

    long countByApproverIdAndStatus(String approverId, ApprovalStatus status);
}
