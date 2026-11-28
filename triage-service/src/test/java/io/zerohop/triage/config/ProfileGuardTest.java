package io.zerohop.triage.config;

import static org.assertj.core.api.Assertions.assertThatCode;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.List;
import org.junit.jupiter.api.Test;

class ProfileGuardTest {
    @Test
    void demoAndProdTogetherRefuseToStart() {
        assertThatThrownBy(() -> ProfileGuard.check(List.of("pg", "demo", "prod"))).isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("demo");
    }

    @Test
    void eitherAloneIsFine() {
        assertThatCode(() -> ProfileGuard.check(List.of("demo", "pg", "kafka"))).doesNotThrowAnyException();
        assertThatCode(() -> ProfileGuard.check(List.of("prod", "pg"))).doesNotThrowAnyException();
    }
}
