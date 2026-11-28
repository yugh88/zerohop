package io.zerohop.triage.routing;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

/**
 * A/B assignment by employee: first 8 hex chars of SHA-256(salt + ":" + employeeId) as an unsigned int, mod 10000,
 * below share * 10000 means treatment. Must match ml-service seed_export.arm_for.
 */
public final class ExperimentAssigner {
    private final String salt;

    public ExperimentAssigner(String salt) {
        this.salt = salt;
    }

    public Arm arm(String employeeId, double treatmentShare) {
        if (treatmentShare < 0 || treatmentShare > 1) {
            throw new IllegalArgumentException("treatmentShare must be in [0, 1]");
        }
        return bucket(employeeId) < treatmentShare * 10000 ? Arm.TREATMENT : Arm.CONTROL;
    }

    int bucket(String employeeId) {
        try {
            byte[] hash = MessageDigest.getInstance("SHA-256").digest((salt + ":" + employeeId).getBytes(StandardCharsets.UTF_8));
            long first8Hex = Long.parseLong(HexFormat.of().formatHex(hash, 0, 4), 16);
            return (int) (first8Hex % 10000);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }
}
