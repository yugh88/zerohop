package io.zerohop.triage.events;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OutboxRepository extends JpaRepository<OutboxEvent, Long> {
    List<OutboxEvent> findByAggregateIdOrderByIdAsc(Long aggregateId);

    long countByPublishedAtIsNull();
}
