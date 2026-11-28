package io.zerohop.triage.config;

import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

/** Caffeine caches (spring.cache.*): the dashboard KPIs, 60 s TTL, evicted by ticket events (throttled). */
@Configuration
@EnableCaching
public class CacheConfig {
}
