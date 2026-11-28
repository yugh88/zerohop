package io.zerohop.triage.events;

import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import java.sql.Connection;
import java.sql.Statement;
import javax.sql.DataSource;
import org.postgresql.PGConnection;
import org.postgresql.PGNotification;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

/**
 * PostgreSQL only: LISTEN zerohop_outbox (fired by the V4 trigger on insert) wakes the relay on every replica right after
 * commit. Polling stays as the fallback, and this listener reconnects with back-off if the connection drops.
 */
@Component
@ConditionalOnProperty(name = "zerohop.scheduling.enabled", havingValue = "true", matchIfMissing = true)
public class OutboxNotifyListener {
    private static final Logger log = LoggerFactory.getLogger(OutboxNotifyListener.class);
    static final String CHANNEL = "zerohop_outbox";

    private final DataSource dataSource;
    private final OutboxRelay relay;
    private volatile boolean running = true;
    private Thread thread;

    public OutboxNotifyListener(DataSource dataSource, OutboxRelay relay) {
        this.dataSource = dataSource;
        this.relay = relay;
    }

    @PostConstruct
    void start() {
        if (!isPostgres()) {
            return;
        }
        thread = Thread.ofVirtual().name("outbox-listen").start(this::loop);
    }

    @PreDestroy
    void stop() {
        running = false;
        if (thread != null) {
            thread.interrupt();
        }
    }

    private void loop() {
        long backoffMs = 1000;
        while (running) {
            try (Connection c = dataSource.getConnection(); Statement st = c.createStatement()) {
                st.execute("LISTEN " + CHANNEL);
                PGConnection pg = c.unwrap(PGConnection.class);
                log.info("Outbox relay listening on {}", CHANNEL);
                backoffMs = 1000;
                while (running) {
                    PGNotification[] notes = pg.getNotifications(5000);
                    if (notes != null && notes.length > 0) {
                        relay.wake();
                    }
                }
            } catch (Exception e) {
                if (!running) {
                    return;
                }
                log.warn("Outbox LISTEN connection lost ({}); retrying in {} ms", e.getClass().getSimpleName(), backoffMs);
                try {
                    Thread.sleep(backoffMs);
                } catch (InterruptedException ie) {
                    return;
                }
                backoffMs = Math.min(backoffMs * 2, 30_000);
            }
        }
    }

    private boolean isPostgres() {
        try (Connection c = dataSource.getConnection()) {
            return c.getMetaData().getDatabaseProductName().toLowerCase().contains("postgres");
        } catch (Exception e) {
            return false;
        }
    }
}
