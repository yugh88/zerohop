package io.zerohop.triage.config;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.cors.CorsConfiguration;

class WebConfigTest {
    private CorsConfiguration cors(List<String> origins) {
        var request = new MockHttpServletRequest("POST", "/api/tickets");
        return new WebConfig().corsConfigurationSource(origins).getCorsConfiguration(request);
    }

    @Test
    void exactOriginsMatchExactly() {
        CorsConfiguration c = cors(List.of("http://localhost:5173"));
        assertThat(c.checkOrigin("http://localhost:5173")).isEqualTo("http://localhost:5173");
        assertThat(c.checkOrigin("http://localhost:5174")).isNull();
        assertThat(c.checkOrigin("https://evil.example")).isNull();
    }

    @Test
    void aPatternAllowsTheHostedDemoAndItsPreviewsOnly() {
        CorsConfiguration c = cors(List.of("https://*.vercel.app"));
        assertThat(c.checkOrigin("https://zerohop-git-main-team.vercel.app")).isNotNull();
        assertThat(c.checkOrigin("http://zerohop.vercel.app")).isNull(); // scheme is part of the pattern
        assertThat(c.checkOrigin("https://vercel.app.evil.example")).isNull();
    }
}
