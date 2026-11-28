package io.zerohop.triage.taxonomy;

import java.util.List;

/**
 * Answers (part of) the one routing question from the employee's own diagnostics before asking them. Applies when the
 * question's options include all of {@code requires}, at least one of {@code anyOf} (if given) and at least
 * {@code minOptions} options; when the named {@code check} holds it either decides one intent or drops some options.
 */
public record QuestionRule(List<String> requires, List<String> anyOf, Integer minOptions, String source, String check, String decide,
                           List<String> drop) {
    public QuestionRule {
        requires = requires == null ? List.of() : List.copyOf(requires);
        anyOf = anyOf == null ? List.of() : List.copyOf(anyOf);
        drop = drop == null ? List.of() : List.copyOf(drop);
    }
}
