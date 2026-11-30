package io.zerohop.triage.ml;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import io.zerohop.triage.ml.dto.ModelInfo;
import java.time.Duration;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class MlWarmupTest {
    @Test
    void retriesUntilTheModelAnswersThenStops() {
        MlClient ml = mock(MlClient.class);
        when(ml.model()).thenReturn(Optional.empty(), Optional.of(mock(ModelInfo.class)));
        assertThat(new MlWarmup(ml, 3, Duration.ZERO).warm()).isEqualTo(2);
        verify(ml, times(2)).model();
    }

    @Test
    void givesUpAfterTheConfiguredAttempts() {
        MlClient ml = mock(MlClient.class);
        when(ml.model()).thenReturn(Optional.empty());
        assertThat(new MlWarmup(ml, 3, Duration.ZERO).warm()).isZero();
        verify(ml, times(3)).model();
    }
}
