package io.zerohop.triage.ml;

import io.github.resilience4j.circuitbreaker.CircuitBreakerRegistry;
import io.github.resilience4j.retry.RetryRegistry;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.autoconfigure.condition.ConditionalOnMissingBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

/** Wires the ml-service client with the "ml" circuit breaker and retry configured in application.yml. */
@Configuration
public class MlClientConfig {
    @Bean
    @ConditionalOnMissingBean(MlClient.class)
    public MlClient mlClient(RestClient.Builder builder, MlProperties props, CircuitBreakerRegistry breakers, RetryRegistry retries,
                             MeterRegistry meters) {
        return new HttpMlClient(HttpMlClient.restClient(builder, props), breakers.circuitBreaker("ml"), retries.retry("ml"), meters);
    }
}
