package io.zerohop.triage.people;

/** Which A/B arm a person is in ("TREATMENT" | "CONTROL"). Implemented by the intake package. */
public interface ArmLookup {
    String armOf(String personId);
}
