package io.zerohop.triage.admin;

import com.fasterxml.jackson.core.type.TypeReference;
import io.zerohop.triage.common.ApiException;
import io.zerohop.triage.common.Json;
import io.zerohop.triage.routing.Mode;
import io.zerohop.triage.routing.PilotSettings;
import io.zerohop.triage.taxonomy.Taxonomy;
import java.time.Clock;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Pilot settings (modes, kill switch, threshold overrides, treatment share). Every change writes an audit row. */
@Service
public class AuditedSettingsService {
    public static final String MODES = "modes";
    public static final String KILL_SWITCH = "killSwitch";
    public static final String THRESHOLD_OVERRIDES = "thresholdOverrides";
    public static final String TREATMENT_SHARE = "treatmentShare";
    public static final String PILOT_START = "pilotStart";
    public static final String QUEUE_POLICY = "queuePolicy";
    public static final String EXPECTED_WORK = "expectedWork";
    public static final List<String> QUEUE_POLICIES = List.of("size-aware", "fifo");
    static final double MAX_THRESHOLD = 0.99;

    private final SettingRepository settings;
    private final SettingsAuditRepository audit;
    private final Taxonomy taxonomy;
    private final Clock clock;
    private final double defaultShare;

    public AuditedSettingsService(SettingRepository settings, SettingsAuditRepository audit, Taxonomy taxonomy, Clock clock,
                                  @Value("${zerohop.experiment.treatment-share}") double defaultShare) {
        this.settings = settings;
        this.audit = audit;
        this.taxonomy = taxonomy;
        this.clock = clock;
        this.defaultShare = defaultShare;
    }

    @Transactional(readOnly = true)
    public PilotSettings current() {
        Map<String, Mode> modes = new LinkedHashMap<>();
        taxonomy.pilotCategories().forEach(c -> modes.put(c, Mode.AUTO));
        read(MODES, new TypeReference<Map<String, Mode>>() { }).ifPresent(modes::putAll);
        boolean kill = read(KILL_SWITCH, new TypeReference<Boolean>() { }).orElse(false);
        Map<String, Double> overrides = read(THRESHOLD_OVERRIDES, new TypeReference<Map<String, Double>>() { }).orElse(Map.of());
        double share = read(TREATMENT_SHARE, new TypeReference<Double>() { }).orElse(defaultShare);
        Instant pilotStart = read(PILOT_START, new TypeReference<Instant>() { }).orElse(null);
        return new PilotSettings(modes, kill, overrides, share, pilotStart);
    }

    /**
     * Applies an admin change. Threshold overrides may only raise the fitted threshold (non-negotiable 8), so the
     * fitted values from the current model are required.
     */
    @Transactional
    public PilotSettings update(SettingsUpdate u, String actorId, Optional<Map<String, Double>> fittedThresholds) {
        Map<String, String> errors = new LinkedHashMap<>();
        if (u.modes() != null) {
            u.modes().forEach((k, v) -> {
                if (!taxonomy.isPilotCategory(k)) {
                    errors.put("modes." + k, "not a pilot category");
                } else if (v == null) {
                    errors.put("modes." + k, "mode required");
                }
            });
        }
        if (u.queuePolicy() != null && !QUEUE_POLICIES.contains(u.queuePolicy())) {
            errors.put("queuePolicy", "must be one of " + QUEUE_POLICIES);
        }
        if (u.treatmentShare() != null && (u.treatmentShare() < 0 || u.treatmentShare() > 1)) {
            errors.put("treatmentShare", "must be between 0 and 1");
        }
        if (u.thresholdOverrides() != null && !u.thresholdOverrides().isEmpty()) {
            Map<String, Double> fitted = fittedThresholds
                    .orElseThrow(() -> ApiException.unavailable("ml-service is unavailable, so fitted thresholds cannot be checked"));
            u.thresholdOverrides().forEach((intent, value) -> {
                if (!taxonomy.hasIntent(intent)) {
                    errors.put("thresholdOverrides." + intent, "unknown intent");
                } else if (value == null || value > MAX_THRESHOLD) {
                    errors.put("thresholdOverrides." + intent, "must be at most " + MAX_THRESHOLD);
                } else if (fitted.containsKey(intent) && value < fitted.get(intent)) {
                    errors.put("thresholdOverrides." + intent, "cannot be below the fitted threshold " + round(fitted.get(intent)));
                }
            });
        }
        if (!errors.isEmpty()) {
            throw ApiException.invalidFields(errors);
        }
        PilotSettings before = current();
        if (u.modes() != null) {
            Map<String, Mode> merged = new LinkedHashMap<>(before.modes());
            merged.putAll(u.modes());
            put(MODES, merged, actorId);
        }
        if (u.killSwitch() != null) {
            put(KILL_SWITCH, u.killSwitch(), actorId);
        }
        if (u.thresholdOverrides() != null) {
            put(THRESHOLD_OVERRIDES, u.thresholdOverrides(), actorId);
        }
        if (u.treatmentShare() != null) {
            put(TREATMENT_SHARE, u.treatmentShare(), actorId);
        }
        if (u.queuePolicy() != null) {
            put(QUEUE_POLICY, u.queuePolicy(), actorId);
        }
        return current();
    }

    /** Writes one setting and its audit row; no-op when the value is unchanged. */
    @Transactional
    public void put(String key, Object value, String actorId) {
        String json = Json.write(value);
        Instant now = clock.instant();
        Optional<Setting> existing = settings.findById(key);
        String old = existing.map(Setting::getValue).orElse(null);
        if (Objects.equals(old, json)) {
            return;
        }
        existing.ifPresentOrElse(s -> s.update(json, now, actorId), () -> settings.save(new Setting(key, json, now, actorId)));
        audit.save(new SettingsAudit(now, actorId, key, old, json));
    }

    /** Queue order for the treatment arm ("size-aware" by default); the control arm is always FIFO. */
    @Transactional(readOnly = true)
    public String queuePolicy() {
        return read(QUEUE_POLICY, new TypeReference<String>() { }).orElse("size-aware");
    }

    /** Expected hands-on hours per intent learned from resolved tickets (overrides the taxonomy's starting values). */
    @Transactional(readOnly = true)
    public Map<String, Double> expectedWork() {
        return read(EXPECTED_WORK, new TypeReference<Map<String, Double>>() { }).orElse(Map.of());
    }

    @Transactional(readOnly = true)
    public List<SettingsAudit> auditTrail() {
        return audit.findTop50ByOrderByIdDesc();
    }

    private <T> Optional<T> read(String key, TypeReference<T> type) {
        return settings.findById(key).map(s -> {
            try {
                return Json.MAPPER.readValue(s.getValue(), type);
            } catch (Exception e) {
                throw new IllegalStateException("Corrupt setting " + key, e);
            }
        });
    }

    private static double round(double v) {
        return Math.round(v * 10000) / 10000.0;
    }
}
