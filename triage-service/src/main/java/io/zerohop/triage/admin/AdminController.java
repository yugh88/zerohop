package io.zerohop.triage.admin;

import io.zerohop.triage.analytics.DashboardController;
import io.zerohop.triage.ml.MlClient;
import io.zerohop.triage.ml.dto.ModelInfo;
import io.zerohop.triage.people.CurrentUser;
import io.zerohop.triage.people.Directory;
import io.zerohop.triage.routing.PilotSettings;
import io.zerohop.triage.taxonomy.Taxonomy;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/** Ops page: modes, kill switch, threshold overrides (never below fitted), treatment share. Every change is audited. */
@RestController
@RequestMapping("/api/admin")
@PreAuthorize("hasRole('admin')")
public class AdminController {
    public record AuditEntry(long id, Instant at, String actorId, String actorName, String key, String oldValue, String newValue) {
    }

    private final AuditedSettingsService settings;
    private final MlClient ml;
    private final CurrentUser currentUser;
    private final Directory directory;
    private final Taxonomy taxonomy;

    public AdminController(AuditedSettingsService settings, MlClient ml, CurrentUser currentUser, Directory directory, Taxonomy taxonomy) {
        this.settings = settings;
        this.ml = ml;
        this.currentUser = currentUser;
        this.directory = directory;
        this.taxonomy = taxonomy;
    }

    @GetMapping("/settings")
    public Map<String, Object> get() {
        return view(ml.model());
    }

    @PutMapping("/settings")
    public Map<String, Object> put(@RequestBody SettingsUpdate update) {
        Optional<ModelInfo> info = ml.model();
        settings.update(update, currentUser.require().getId(), info.map(ModelInfo::thresholds));
        return view(info);
    }

    private Map<String, Object> view(Optional<ModelInfo> info) {
        PilotSettings s = settings.current();
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("modes", s.modes());
        out.put("killSwitch", s.killSwitch());
        out.put("thresholdOverrides", s.thresholdOverrides());
        out.put("treatmentShare", s.treatmentShare());
        out.put("pilotStart", s.pilotStart());
        out.put("queuePolicy", settings.queuePolicy());
        out.put("expectedWork", settings.expectedWork());
        out.put("pilotCategories", taxonomy.pilotCategories());
        out.put("thresholds", DashboardController.thresholds(info, s.thresholdOverrides(), taxonomy));
        out.put("mlAvailable", info.isPresent() && ml.available());
        out.put("modelVersion", info.map(ModelInfo::modelVersion).orElse(null));
        out.put("evaluation", info.map(ModelInfo::evaluation).orElse(Map.of()));
        List<AuditEntry> audit = settings.auditTrail().stream().map(a -> new AuditEntry(a.getId(), a.getAt(), a.getActorId(),
                directory.nameOf(a.getActorId()), a.getKey(), a.getOldValue(), a.getNewValue())).toList();
        out.put("audit", audit);
        return out;
    }
}
