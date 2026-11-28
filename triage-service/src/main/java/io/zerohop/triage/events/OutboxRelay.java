package io.zerohop.triage.events;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Clock;
import java.time.Duration;
import java.time.OffsetDateTime;
import java.util.List;
import javax.sql.DataSource;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.support.TransactionTemplate;

/**
 * Transactional outbox relay (doc 07 section 3.3): every second, take up to 100 unpublished rows in id order
 * (FOR UPDATE SKIP LOCKED on PostgreSQL so replicas relay in parallel without double-sending), publish, mark.
 * At-least-once: a crash between publish and mark re-sends; consumers dedupe on eventId.
 */
@Component
public class OutboxRelay {
    private static final Logger log = LoggerFactory.getLogger(OutboxRelay.class);
    static final int BATCH = 100;

    private final JdbcTemplate jdbc;
    private final TransactionTemplate tx;
    private final DomainEventPublisher publisher;
    private final Clock clock;
    private final boolean postgres;

    public OutboxRelay(JdbcTemplate jdbc, TransactionTemplate tx, DomainEventPublisher publisher, Clock clock, DataSource dataSource,
                       MeterRegistry meters) {
        this.jdbc = jdbc;
        this.tx = tx;
        this.publisher = publisher;
        this.clock = clock;
        this.postgres = isPostgres(dataSource);
        Gauge.builder("zerohop.outbox.lag.seconds", this, OutboxRelay::lagSeconds)
                .description("Age of the oldest unpublished outbox event").register(meters);
    }

    private final java.util.concurrent.ExecutorService waker = java.util.concurrent.Executors.newSingleThreadExecutor(
            Thread.ofVirtual().name("outbox-wake").factory());
    private final java.util.concurrent.atomic.AtomicBoolean wakePending = new java.util.concurrent.atomic.AtomicBoolean();

    @Scheduled(fixedDelayString = "${zerohop.outbox.relay-delay-ms:5000}")
    public void scheduled() {
        relayOnce();
    }

    /** Relay soon, off the caller's thread; wake-ups that arrive while one is pending coalesce into it. */
    public void wake() {
        if (wakePending.compareAndSet(false, true)) {
            waker.execute(() -> {
                wakePending.set(false);
                try {
                    while (relayOnce() == BATCH) {
                        // keep draining full batches
                    }
                } catch (RuntimeException e) {
                    log.warn("Outbox wake-up relay failed ({}); polling will retry", e.getClass().getSimpleName());
                }
            });
        }
    }

    @jakarta.annotation.PreDestroy
    void stop() {
        waker.shutdownNow();
    }

    /** Relays one batch; returns how many events were published. */
    public int relayOnce() {
        Integer n = tx.execute(status -> {
            List<OutboxMessage> batch = jdbc.query(selectSql(),
                    (rs, i) -> new OutboxMessage(rs.getLong("id"), rs.getString("event_id"), rs.getLong("aggregate_id"),
                            rs.getString("type"), rs.getString("payload")), BATCH);
            int published = 0;
            for (OutboxMessage m : batch) {
                try {
                    publisher.publish(m);
                } catch (Exception e) {
                    // Keep order per ticket: stop at the first failure; the row is retried on the next run.
                    jdbc.update("update outbox set attempts = attempts + 1 where id = ?", m.id());
                    log.warn("Outbox publish failed for event {} ({}); will retry", m.eventId(), e.getClass().getSimpleName());
                    break;
                }
                jdbc.update("update outbox set published_at = ?, attempts = attempts + 1 where id = ?",
                        Timestamp.from(clock.instant()), m.id());
                published++;
            }
            return published;
        });
        return n == null ? 0 : n;
    }

    String selectSql() {
        String sql = "select id, event_id, aggregate_id, type, payload from outbox where published_at is null order by id limit ?";
        return postgres ? sql + " for update skip locked" : sql;
    }

    double lagSeconds() {
        try {
            OffsetDateTime oldest = jdbc.queryForObject("select min(created_at) from outbox where published_at is null",
                    OffsetDateTime.class);
            return oldest == null ? 0 : Math.max(0, Duration.between(oldest.toInstant(), clock.instant()).toMillis() / 1000.0);
        } catch (RuntimeException e) {
            return Double.NaN;
        }
    }

    private static boolean isPostgres(DataSource ds) {
        try (Connection c = ds.getConnection()) {
            return c.getMetaData().getDatabaseProductName().toLowerCase().contains("postgres");
        } catch (SQLException e) {
            return false;
        }
    }
}
