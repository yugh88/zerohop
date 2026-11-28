package io.zerohop.triage.taxonomy;

import java.util.List;

/** A dynamic intake field. kind is select | text | date; prefillFrom names a diagnostics value that can pre-fill it (editable). */
public record FieldDef(String key, String label, String kind, List<String> options, boolean required, String prefillFrom) {
    public FieldDef(String key, String label, String kind, List<String> options, boolean required) {
        this(key, label, kind, options, required, null);
    }

    public FieldDef {
        options = options == null ? List.of() : List.copyOf(options);
    }
}
