package io.zerohop.triage.intake;

import java.time.Instant;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface AnalysisRepository extends JpaRepository<Analysis, String> {
    @Modifying
    @Query("delete from Analysis a where a.createdAt < :before")
    int deleteOlderThan(@Param("before") Instant before);
}
