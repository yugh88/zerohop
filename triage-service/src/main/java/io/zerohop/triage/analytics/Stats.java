package io.zerohop.triage.analytics;

import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.SplittableRandom;

/** Statistics for the pilot dashboard (doc 05 "Analysis"). Pure functions, no Spring. */
public final class Stats {
    static final double Z95 = 1.959963984540054;

    private Stats() {
    }

    /** Effect of treatment versus control: difference (treatment - control), 95% CI, two-sided p-value. */
    public record Effect(double difference, double ciLow, double ciHigh, double pValue, double z) {
    }

    public static double mean(double[] x) {
        if (x.length == 0) {
            return Double.NaN;
        }
        double s = 0;
        for (double v : x) {
            s += v;
        }
        return s / x.length;
    }

    /** Sample variance (n - 1). */
    public static double variance(double[] x) {
        if (x.length < 2) {
            return Double.NaN;
        }
        double m = mean(x);
        double s = 0;
        for (double v : x) {
            s += (v - m) * (v - m);
        }
        return s / (x.length - 1);
    }

    /** Percentile with linear interpolation between order statistics, q in [0, 1]. */
    public static double percentile(double[] x, double q) {
        if (x.length == 0) {
            return Double.NaN;
        }
        double[] s = x.clone();
        Arrays.sort(s);
        double pos = q * (s.length - 1);
        int lo = (int) Math.floor(pos);
        int hi = (int) Math.ceil(pos);
        return s[lo] + (s[hi] - s[lo]) * (pos - lo);
    }

    /** Error function, Abramowitz and Stegun 7.1.26 (|error| < 1.5e-7). */
    public static double erf(double x) {
        double sign = Math.signum(x);
        double ax = Math.abs(x);
        double t = 1.0 / (1.0 + 0.3275911 * ax);
        double poly = t * (0.254829592 + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429))));
        return sign * (1.0 - poly * Math.exp(-ax * ax));
    }

    public static double normalCdf(double z) {
        return 0.5 * (1.0 + erf(z / Math.sqrt(2.0)));
    }

    public static double twoSidedP(double z) {
        return Math.max(0, Math.min(1, 2.0 * (1.0 - normalCdf(Math.abs(z)))));
    }

    /** Welch test with the normal approximation (n > 30 per arm): difference of means, treatment - control. */
    public static Effect welch(double[] treatment, double[] control) {
        if (treatment.length < 2 || control.length < 2) {
            return new Effect(Double.NaN, Double.NaN, Double.NaN, Double.NaN, Double.NaN);
        }
        double diff = mean(treatment) - mean(control);
        double se = Math.sqrt(variance(treatment) / treatment.length + variance(control) / control.length);
        double z = se == 0 ? 0 : diff / se;
        return new Effect(diff, diff - Z95 * se, diff + Z95 * se, se == 0 ? 1 : twoSidedP(z), z);
    }

    /** Percentile bootstrap 95% CI of mean(treatment) - mean(control); seeded, so the dashboard is reproducible. */
    public static double[] bootstrapMeanDiffCi(double[] treatment, double[] control, int resamples, long seed) {
        if (treatment.length == 0 || control.length == 0) {
            return new double[]{Double.NaN, Double.NaN};
        }
        SplittableRandom rng = new SplittableRandom(seed);
        double[] diffs = new double[resamples];
        for (int r = 0; r < resamples; r++) {
            diffs[r] = resampleMean(treatment, rng) - resampleMean(control, rng);
        }
        return new double[]{percentile(diffs, 0.025), percentile(diffs, 0.975)};
    }

    private static double resampleMean(double[] x, SplittableRandom rng) {
        double s = 0;
        for (int i = 0; i < x.length; i++) {
            s += x[rng.nextInt(x.length)];
        }
        return s / x.length;
    }

    /** Two-proportion z-test (pooled SE for the test, unpooled Wald SE for the CI of p1 - p2). */
    public static Effect twoProportion(long x1, long n1, long x2, long n2) {
        if (n1 == 0 || n2 == 0) {
            return new Effect(Double.NaN, Double.NaN, Double.NaN, Double.NaN, Double.NaN);
        }
        double p1 = (double) x1 / n1;
        double p2 = (double) x2 / n2;
        double pooled = (double) (x1 + x2) / (n1 + n2);
        double sePooled = Math.sqrt(pooled * (1 - pooled) * (1.0 / n1 + 1.0 / n2));
        double seWald = Math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2);
        double diff = p1 - p2;
        double z = sePooled == 0 ? 0 : diff / sePooled;
        return new Effect(diff, diff - Z95 * seWald, diff + Z95 * seWald, sePooled == 0 ? 1 : twoSidedP(z), z);
    }

    /** Population Stability Index: sum over keys of (a - e) * ln(a / e), with epsilon smoothing of both shares. */
    public static double psi(Map<String, Double> actual, Map<String, Double> expected, List<String> keys, double epsilon) {
        double sum = 0;
        for (String k : keys) {
            double a = actual.getOrDefault(k, 0.0) + epsilon;
            double e = expected.getOrDefault(k, 0.0) + epsilon;
            sum += (a - e) * Math.log(a / e);
        }
        return sum;
    }

    public static double[] toArray(List<Double> values) {
        return values.stream().mapToDouble(Double::doubleValue).toArray();
    }
}
