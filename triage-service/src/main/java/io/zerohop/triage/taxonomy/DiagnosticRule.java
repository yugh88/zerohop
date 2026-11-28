package io.zerohop.triage.taxonomy;

/**
 * A diagnostics rule for an intent: when the named {@code check} holds, either correct the intent ({@code correctTo})
 * or recommend a next step ({@code recommend}). The first matching correction in list order wins.
 */
public record DiagnosticRule(String check, String correctTo, String recommend) {
}
