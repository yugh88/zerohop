package io.zerohop.triage.analytics;

import io.zerohop.triage.events.TicketEventPublished;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

/**
 * Ticket events (relayed from the outbox) evict the KPI cache, at most once per {@code zerohop.cache.kpi-evict-min-interval}:
 * evicting on every event would recompute the dashboard (bootstrap CIs) several times a second at production volume.
 */
@Component
public class KpiCacheEvictor {
    public static final String CACHE = "kpi";

    private final CacheManager caches;
    private final Clock clock;
    private final Duration minInterval;
    private final AtomicReference<Instant> lastEvicted = new AtomicReference<>(Instant.EPOCH);

    public KpiCacheEvictor(CacheManager caches, Clock clock, @Value("${zerohop.cache.kpi-evict-min-interval:PT10S}") Duration minInterval) {
        this.caches = caches;
        this.clock = clock;
        this.minInterval = minInterval;
    }

    @EventListener
    public void on(TicketEventPublished e) {
        Instant now = clock.instant();
        Instant last = lastEvicted.get();
        if (Duration.between(last, now).compareTo(minInterval) >= 0 && lastEvicted.compareAndSet(last, now)) {
            evictNow();
        }
    }

    public void evictNow() {
        Cache c = caches.getCache(CACHE);
        if (c != null) {
            c.clear();
        }
    }
}
