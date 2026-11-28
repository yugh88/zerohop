package io.zerohop.triage.config;

import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;

/** Background jobs (outbox relay, approval timers, auto-close). Tests switch it off and drive jobs directly. */
@Configuration
@EnableScheduling
@ConditionalOnProperty(name = "zerohop.scheduling.enabled", havingValue = "true", matchIfMissing = true)
public class SchedulingConfig {
}
