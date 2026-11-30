package io.zerohop.triage.workflow;

import io.zerohop.triage.admin.AuditedSettingsService;
import io.zerohop.triage.analytics.Stats;
import java.time.Clock;
import java.time.Duration;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/**
 * Weekly: median hands-on time per intent (claimed -> resolved) over the last 90 days, from intents with at least
 * {@value #MIN_SAMPLES} resolved tickets, stored as the audited setting "expectedWork". Intents with too little data keep
 * the taxonomy's starting estimate.
 */
@Component
public class ExpectedWorkRefresher {
    static final int MIN_SAMPLES = 20;
    static final Duration LOOKBACK = Duration.ofDays(90);

    private final JdbcTemplate jdbc;
    private final AuditedSettingsService settings;
    private final Clock clock;

    public ExpectedWorkRefresher(JdbcTemplate jdbc, AuditedSettingsService settings, Clock clock) {
        this.jdbc = jdbc;
        this.settings = settings;
        this.clock = clock;
    }

    @Scheduled(cron = "${zerohop.queue.expected-work-cron:0 30 3 * * MON}")
    public void scheduled() {
        refresh();
    }

    public Map<String, Double> refresh() {
        OffsetDateTime since = OffsetDateTime.ofInstant(clock.instant().minus(LOOKBACK), ZoneOffset.UTC);
        Map<String, List<Double>> hours = new HashMap<>();
        jdbc.query("select t.intent, c.at, r.at from tickets t "
                        + "join ticket_events c on c.ticket_id = t.id and c.type = 'claimed' "
                        + "join ticket_events r on r.ticket_id = t.id and r.type = 'resolved' "
                        + "where t.intent is not null and t.showcase = false and r.at >= ? and r.at > c.at", rs -> {
                    double h = Duration.between(rs.getObject(2, OffsetDateTime.class), rs.getObject(3, OffsetDateTime.class)).toMinutes() / 60.0;
                    hours.computeIfAbsent(rs.getString(1), k -> new ArrayList<>()).add(h);
                }, since);
        Map<String, Double> learned = new TreeMap<>();
        hours.forEach((intent, xs) -> {
            if (xs.size() >= MIN_SAMPLES) {
                learned.put(intent, Math.round(Stats.percentile(Stats.toArray(xs), 0.5) * 100) / 100.0);
            }
        });
        if (!learned.isEmpty()) {
            settings.put(AuditedSettingsService.EXPECTED_WORK, learned, "system");
        }
        return learned;
    }
}
