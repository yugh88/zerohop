package io.zerohop.triage.admin;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface SettingsAuditRepository extends JpaRepository<SettingsAudit, Long> {
    List<SettingsAudit> findTop50ByOrderByIdDesc();
}
