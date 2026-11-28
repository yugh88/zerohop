package io.zerohop.triage.analytics;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

import java.util.List;
import java.util.Map;
import java.util.Random;
import org.junit.jupiter.api.Test;

class StatsTest {
    @Test
    void normalCdfMatchesKnownValues() {
        assertThat(Stats.normalCdf(1.96)).isCloseTo(0.9750, within(1e-4));
        assertThat(Stats.normalCdf(0)).isCloseTo(0.5, within(1e-9));
        assertThat(Stats.normalCdf(-1.0)).isCloseTo(0.158655, within(1e-5));
        assertThat(Stats.normalCdf(2.575829)).isCloseTo(0.995, within(1e-5));
        assertThat(Stats.normalCdf(1.3) + Stats.normalCdf(-1.3)).isCloseTo(1.0, within(1e-9));
    }

    @Test
    void erfAndTwoSidedP() {
        assertThat(Stats.erf(1.0)).isCloseTo(0.8427008, within(2e-7));
        assertThat(Stats.twoSidedP(1.96)).isCloseTo(0.05, within(1e-3));
        assertThat(Stats.twoSidedP(0)).isCloseTo(1.0, within(1e-9));
    }

    @Test
    void meanVariancePercentile() {
        double[] x = {1, 2, 3, 4, 10};
        assertThat(Stats.mean(x)).isEqualTo(4.0);
        assertThat(Stats.variance(x)).isCloseTo(12.5, within(1e-9));
        assertThat(Stats.percentile(x, 0.5)).isEqualTo(3.0);
        assertThat(Stats.percentile(x, 0.9)).isCloseTo(7.6, within(1e-9));
        assertThat(Stats.mean(new double[0])).isNaN();
    }

    @Test
    void bootstrapCiContainsTheTrueDifference() {
        Random r = new Random(7);
        double[] treatment = new double[400];
        double[] control = new double[400];
        for (int i = 0; i < 400; i++) {
            treatment[i] = 10 + r.nextGaussian() * 3; // true mean 10
            control[i] = 14 + r.nextGaussian() * 3;   // true mean 14 -> true difference -4
        }
        double[] ci = Stats.bootstrapMeanDiffCi(treatment, control, 1000, 42);
        assertThat(ci[0]).isLessThan(-4.0);
        assertThat(ci[1]).isGreaterThan(-4.0);
        assertThat(ci[1] - ci[0]).isLessThan(1.5);
        // seeded: the same input gives the same interval
        assertThat(Stats.bootstrapMeanDiffCi(treatment, control, 1000, 42)).containsExactly(ci);
    }

    @Test
    void welchDetectsARealDifferenceAndNotANullOne() {
        Random r = new Random(1);
        double[] a = new double[300];
        double[] b = new double[300];
        double[] c = new double[300];
        for (int i = 0; i < 300; i++) {
            a[i] = r.nextGaussian();
            b[i] = r.nextGaussian() + 0.5;
            c[i] = r.nextGaussian();
        }
        Stats.Effect real = Stats.welch(a, b);
        assertThat(real.difference()).isCloseTo(-0.5, within(0.2));
        assertThat(real.pValue()).isLessThan(0.001);
        assertThat(real.ciLow()).isLessThan(real.difference());
        assertThat(Stats.welch(a, c).pValue()).isGreaterThan(0.05);
    }

    @Test
    void twoProportionZTest() {
        // 10/100 vs 32/100: pooled p = 0.21, SE = 0.0576, z = -3.819, p < 0.001
        Stats.Effect e = Stats.twoProportion(10, 100, 32, 100);
        assertThat(e.difference()).isCloseTo(-0.22, within(1e-9));
        assertThat(e.z()).isCloseTo(-3.819, within(0.001));
        assertThat(e.pValue()).isLessThan(0.001);
        assertThat(e.ciHigh()).isLessThan(0);
        assertThat(Stats.twoProportion(0, 0, 1, 2).pValue()).isNaN();
    }

    @Test
    void psiOfIdenticalDistributionsIsZeroAndGrowsWithShift() {
        Map<String, Double> e = Map.of("a", 0.5, "b", 0.3, "c", 0.2);
        List<String> keys = List.of("a", "b", "c");
        assertThat(Stats.psi(e, e, keys, 1e-4)).isCloseTo(0.0, within(1e-12));
        double small = Stats.psi(Map.of("a", 0.45, "b", 0.35, "c", 0.2), e, keys, 1e-4);
        double big = Stats.psi(Map.of("a", 0.1, "b", 0.3, "c", 0.6), e, keys, 1e-4);
        assertThat(small).isBetween(0.0, 0.1);
        assertThat(big).isGreaterThan(0.2);
        // a class missing in the actual mix stays finite thanks to the epsilon
        assertThat(Stats.psi(Map.of("a", 1.0), e, keys, 1e-4)).isFinite();
    }
}
