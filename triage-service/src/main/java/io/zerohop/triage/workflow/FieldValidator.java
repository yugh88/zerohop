package io.zerohop.triage.workflow;

import io.zerohop.triage.taxonomy.FieldDef;
import io.zerohop.triage.taxonomy.Intent;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.LinkedHashMap;
import java.util.Map;

/** Validates the dynamic fields of an intent: required, select options, ISO dates. Unknown keys are dropped. */
public final class FieldValidator {
    private FieldValidator() {
    }

    public record Result(Map<String, Object> clean, Map<String, String> errors) {
    }

    public static Result validate(Intent intent, Map<String, Object> given) {
        Map<String, Object> clean = new LinkedHashMap<>();
        Map<String, String> errors = new LinkedHashMap<>();
        for (FieldDef f : intent.fields()) {
            Object raw = given.get(f.key());
            String value = raw == null ? "" : String.valueOf(raw).trim();
            if (value.isEmpty()) {
                if (f.required()) {
                    errors.put("fields." + f.key(), f.label() + " is required");
                }
                continue;
            }
            if (value.length() > 2000) {
                errors.put("fields." + f.key(), "Too long");
                continue;
            }
            switch (f.kind()) {
                case "select" -> {
                    if (!f.options().contains(value)) {
                        errors.put("fields." + f.key(), "Choose one of the listed options");
                        continue;
                    }
                }
                case "date" -> {
                    try {
                        LocalDate.parse(value);
                    } catch (DateTimeParseException e) {
                        errors.put("fields." + f.key(), "Use a date like 2026-12-31");
                        continue;
                    }
                }
                default -> {
                }
            }
            clean.put(f.key(), value);
        }
        return new Result(clean, errors);
    }
}
