package io.zerohop.triage.workflow;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface RerouteFeedbackRepository extends JpaRepository<RerouteFeedback, Long> {
    List<RerouteFeedback> findByTicketId(Long ticketId);
}
