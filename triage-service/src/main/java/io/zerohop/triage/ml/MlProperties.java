package io.zerohop.triage.ml;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties("zerohop.ml")
public record MlProperties(String baseUrl, Duration connectTimeout, Duration readTimeout) {
    public MlProperties {
        baseUrl = baseUrl == null ? "http://localhost:8000" : baseUrl;
        connectTimeout = connectTimeout == null ? Duration.ofMillis(300) : connectTimeout;
        readTimeout = readTimeout == null ? Duration.ofMillis(800) : readTimeout;
    }
}
