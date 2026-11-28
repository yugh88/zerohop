package io.zerohop.triage.routing;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;

class ExperimentAssignerTest {
    private final ExperimentAssigner assigner = new ExperimentAssigner("zerohop-pilot-1");

    @Test
    void matchesPythonSeedExportForDemoPersonas() {
        // Same hash as ml-service/zerohop_ml/seed_export.py::arm_for (non-negotiable 7)
        assertThat(assigner.arm("u-emp-6", 0.5)).isEqualTo(Arm.TREATMENT);
        assertThat(assigner.arm("u-emp-1", 0.5)).isEqualTo(Arm.CONTROL);
    }

    @Test
    void bucketIsTheFirstEightHexCharsOfSha256ModTenThousand() {
        // sha256("zerohop-pilot-1:u-emp-6")[:8] as unsigned int, mod 10000 (computed with Python hashlib)
        assertThat(assigner.bucket("u-emp-6")).isEqualTo(1140);
        assertThat(assigner.bucket("u-emp-1")).isEqualTo(8575);
    }

    @Test
    void tenThousandIdsSplitFiftyFiftyWithinTwoPoints() {
        long treated = IntStream.range(0, 10_000).mapToObj(i -> "u-e-" + i).filter(id -> assigner.arm(id, 0.5) == Arm.TREATMENT).count();
        assertThat(treated / 10_000.0).isBetween(0.48, 0.52);
    }

    @Test
    void sameEmployeeAlwaysGetsTheSameArm() {
        assertThat(assigner.arm("u-e-42", 0.5)).isEqualTo(assigner.arm("u-e-42", 0.5));
    }

    @Test
    void shareZeroAndOneAreAllControlAndAllTreatment() {
        assertThat(assigner.arm("u-emp-6", 0.0)).isEqualTo(Arm.CONTROL);
        assertThat(assigner.arm("u-emp-1", 1.0)).isEqualTo(Arm.TREATMENT);
    }

    @Test
    void rejectsShareOutsideZeroToOne() {
        assertThatThrownBy(() -> assigner.arm("x", 1.5)).isInstanceOf(IllegalArgumentException.class);
    }
}
