package io.zerohop.triage.ml;

import java.time.Duration;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

/**
 * Wakes ml-service as soon as triage-service is ready, on a virtual thread, so on scale-to-zero hosting both cold-start
 * in parallel and the first employee's analysis gets the model instead of the legacy fallback. Never blocks startup;
 * at most {@code attempts} calls (the circuit breaker needs 20 calls before it can open).
 */
@Component
public class MlWarmup {
    private static final Logger log = LoggerFactory.getLogger(MlWarmup.class);
    private final MlClient ml;
    private final int attempts;
    private final Duration pause;

    public MlWarmup(MlClient ml, @Value("${zerohop.ml.warmup-attempts:3}") int attempts,
                    @Value("${zerohop.ml.warmup-pause:PT5S}") Duration pause) {
        this.ml = ml;
        this.attempts = attempts;
        this.pause = pause;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void onReady() {
        if (attempts <= 0) {
            return; // switched off (tests)
        }
        Thread.ofVirtual().name("ml-warmup").start(this::warm);
    }

    /** Returns the attempt that reached ml-service (1-based), or 0 if none did. */
    int warm() {
        for (int i = 1; i <= attempts; i++) {
            if (ml.model().isPresent()) {
                log.info("ml-service is warm (attempt {})", i);
                return i;
            }
            if (i < attempts) {
                try {
                    Thread.sleep(pause);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    return 0;
                }
            }
        }
        log.info("ml-service did not answer the warm-up; analyses fall back to legacy routing until it does");
        return 0;
    }
}
