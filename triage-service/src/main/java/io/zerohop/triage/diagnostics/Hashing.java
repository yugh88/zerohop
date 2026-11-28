package io.zerohop.triage.diagnostics;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

/** Deterministic per-employee bytes so simulated diagnostics are repeatable in demos and tests. */
final class Hashing {
    private Hashing() {
    }

    static int[] bytes(String namespace, String employeeId) {
        try {
            byte[] h = MessageDigest.getInstance("SHA-256").digest((namespace + ":" + employeeId).getBytes(StandardCharsets.UTF_8));
            int[] out = new int[h.length];
            for (int i = 0; i < h.length; i++) {
                out[i] = h[i] & 0xff;
            }
            return out;
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    /** Value in [min, max] from two hash bytes. */
    static int range(int[] b, int i, int min, int max) {
        int v = (b[i] << 8) | b[i + 1];
        return min + v % (max - min + 1);
    }
}
