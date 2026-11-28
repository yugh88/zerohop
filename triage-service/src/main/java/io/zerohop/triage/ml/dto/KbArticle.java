package io.zerohop.triage.ml.dto;

import java.util.List;

public record KbArticle(String id, String intent, String title, List<String> steps, SelfService selfService, double score) {
    public KbArticle {
        steps = steps == null ? List.of() : List.copyOf(steps);
    }
}
