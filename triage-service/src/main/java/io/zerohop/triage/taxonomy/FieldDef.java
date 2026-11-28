package io.zerohop.triage.taxonomy;

import java.util.List;

/** A dynamic intake field. kind is select | text | date. */
public record FieldDef(String key, String label, String kind, List<String> options, boolean required) {
    public FieldDef {
        options = options == null ? List.of() : List.copyOf(options);
    }
}
