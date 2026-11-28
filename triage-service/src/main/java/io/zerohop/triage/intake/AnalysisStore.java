package io.zerohop.triage.intake;

import java.time.Clock;
import java.time.Duration;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/** Intake analysis snapshots, kept 24 h so ticket creation reuses exactly what the employee saw. */
@Component
public class AnalysisStore {
    private final AnalysisRepository repo;
    private final Clock clock;
    private final Duration ttl;

    public AnalysisStore(AnalysisRepository repo, Clock clock, @Value("${zerohop.workflow.analysis-ttl}") Duration ttl) {
        this.repo = repo;
        this.clock = clock;
        this.ttl = ttl;
    }

    @Transactional
    public Analysis save(String requesterId, String text, String selectedCategory, Map<String, Object> result) {
        return repo.save(new Analysis(UUID.randomUUID().toString(), requesterId, text, selectedCategory, result, clock.instant()));
    }

    /** The requester's own analysis, if it exists and has not expired. */
    @Transactional(readOnly = true)
    public Optional<Analysis> find(String id, String requesterId) {
        if (id == null) {
            return Optional.empty();
        }
        return repo.findById(id).filter(a -> a.getRequesterId().equals(requesterId))
                .filter(a -> a.getCreatedAt().plus(ttl).isAfter(clock.instant()));
    }

    @Scheduled(cron = "0 7 * * * *")
    @Transactional
    public int purgeExpired() {
        return repo.deleteOlderThan(clock.instant().minus(ttl));
    }
}
