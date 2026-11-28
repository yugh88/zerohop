package io.zerohop.triage.ml;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.client.ExpectedCount.once;
import static org.springframework.test.web.client.ExpectedCount.times;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.content;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withException;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withServerError;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.retry.Retry;
import io.github.resilience4j.retry.RetryConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.zerohop.triage.ml.dto.Candidate;
import io.zerohop.triage.ml.dto.Classification;
import java.net.SocketTimeoutException;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class HttpMlClientTest {
    static final String CLASSIFY = """
            {"intent":"vpn_connectivity","confidence":0.9999,"threshold":0.8549,"aboveThreshold":true,
             "top":[{"intent":"vpn_connectivity","p":0.9999},{"intent":"software_install","p":0.0}],
             "conformalSet":["vpn_connectivity"],"evidenceTokens":3,
             "explanation":[{"term":"anyconnect","weight":0.3797}],"modelVersion":"tfidf-lr+svm-20261128-s7","latencyMs":7.83}""";

    MockRestServiceServer server;
    SimpleMeterRegistry meters;
    CircuitBreaker breaker;
    HttpMlClient client;

    @BeforeEach
    void setUp() {
        RestClient.Builder builder = RestClient.builder();
        server = MockRestServiceServer.bindTo(builder).build();
        meters = new SimpleMeterRegistry();
        breaker = CircuitBreaker.of("ml", CircuitBreakerConfig.custom().slidingWindowSize(4).minimumNumberOfCalls(4)
                .failureRateThreshold(50).waitDurationInOpenState(Duration.ofSeconds(30)).build());
        Retry retry = Retry.of("ml", RetryConfig.custom().maxAttempts(2).waitDuration(Duration.ofMillis(1))
                .ignoreExceptions(CallNotPermittedException.class).build());
        client = new HttpMlClient(builder.baseUrl("http://ml").build(), breaker, retry, meters);
    }

    @Test
    void classifyHappyPathParsesTheContract() {
        server.expect(once(), requestTo("http://ml/v1/classify")).andExpect(method(HttpMethod.POST))
                .andExpect(content().json("{\"text\":\"AnyConnect stuck on connecting\"}"))
                .andRespond(withSuccess(CLASSIFY, MediaType.APPLICATION_JSON));
        Classification c = client.classify("AnyConnect stuck on connecting").orElseThrow();
        assertThat(c.intent()).isEqualTo("vpn_connectivity");
        assertThat(c.aboveThreshold()).isTrue();
        assertThat(c.evidenceTokens()).isEqualTo(3);
        assertThat(c.top()).hasSize(2);
        assertThat(c.explanation().get(0).term()).isEqualTo("anyconnect");
        assertThat(c.modelVersion()).startsWith("tfidf");
        server.verify();
    }

    @Test
    void timeoutIsRetriedOnceThenFallsBackToEmpty() {
        server.expect(times(2), requestTo("http://ml/v1/classify")).andRespond(withException(new SocketTimeoutException("read timed out")));
        assertThat(client.classify("vpn")).isEmpty();
        assertThat(meters.counter("zerohop.ml.fallback", "endpoint", "classify").count()).isEqualTo(1.0);
        server.verify();
    }

    @Test
    void retrySucceedsOnSecondAttempt() {
        server.expect(once(), requestTo("http://ml/v1/classify")).andRespond(withServerError());
        server.expect(once(), requestTo("http://ml/v1/classify")).andRespond(withSuccess(CLASSIFY, MediaType.APPLICATION_JSON));
        assertThat(client.classify("vpn")).isPresent();
        server.verify();
    }

    @Test
    void circuitOpensAfterFailuresAndThenStopsCallingMl() {
        // 2 calls x 2 attempts = 4 failures -> window full, 100% failure -> OPEN
        server.expect(times(4), requestTo("http://ml/v1/classify")).andRespond(withServerError());
        assertThat(client.classify("a")).isEmpty();
        assertThat(client.classify("b")).isEmpty();
        assertThat(breaker.getState()).isEqualTo(CircuitBreaker.State.OPEN);
        assertThat(client.available()).isFalse();
        // Open circuit: no HTTP call is made at all, the desk gets the fallback immediately.
        assertThat(client.classify("c")).isEmpty();
        assertThat(client.searchKb("c", Map.of(), 3)).isEmpty();
        server.verify();
        assertThat(meters.counter("zerohop.ml.fallback", "endpoint", "classify").count()).isEqualTo(3.0);
    }

    @Test
    void analyzeReturnsClassificationFixesAndSimilarityInOneRequest() {
        server.expect(once(), requestTo("http://ml/v1/analyze")).andExpect(method(HttpMethod.POST))
                .andExpect(content().json("{\"text\":\"vpn drops\",\"candidates\":[{\"id\":\"12\",\"text\":\"vpn keeps dropping\"}],\"k\":3}"))
                .andRespond(withSuccess("{\"classification\":" + CLASSIFY + ",\"guidedFixes\":[{\"id\":\"KB-102\",\"intent\":\"vpn_connectivity\","
                        + "\"title\":\"VPN keeps dropping\",\"steps\":[\"Reconnect\"],\"score\":0.6}],\"similar\":[{\"id\":\"12\",\"score\":0.71}]}",
                        MediaType.APPLICATION_JSON));
        var r = client.analyze("vpn drops", List.of(new Candidate("12", "vpn keeps dropping")), 3).orElseThrow();
        assertThat(r.classification().intent()).isEqualTo("vpn_connectivity");
        assertThat(r.guidedFixes()).singleElement().satisfies(f -> assertThat(f.id()).isEqualTo("KB-102"));
        assertThat(r.similar()).singleElement().satisfies(x -> assertThat(x.score()).isEqualTo(0.71));
        server.verify();
    }

    @Test
    void analyzeFallsBackToEmptyAfterOneRetry() {
        server.expect(times(2), requestTo("http://ml/v1/analyze")).andRespond(withServerError());
        assertThat(client.analyze("vpn", List.of(), 3)).isEmpty();
        assertThat(meters.counter("zerohop.ml.fallback", "endpoint", "analyze").count()).isEqualTo(1.0);
        server.verify();
    }

    @Test
    void kbSearchAndSimilarParseArrays() {
        server.expect(once(), requestTo("http://ml/v1/kb/search")).andRespond(withSuccess("""
                [{"id":"KB-201","intent":"laptop_slow","title":"Laptop slow","steps":["Restart"],
                  "selfService":{"action":"health_check","label":"Run health check"},"score":0.5}]""", MediaType.APPLICATION_JSON));
        server.expect(once(), requestTo("http://ml/v1/similar")).andRespond(withSuccess("[{\"id\":\"12\",\"score\":0.71}]",
                MediaType.APPLICATION_JSON));
        assertThat(client.searchKb("slow laptop", Map.of("laptop_slow", 0.9), 3)).singleElement()
                .satisfies(a -> assertThat(a.selfService().action()).isEqualTo("health_check"));
        assertThat(client.similar("vpn drops", List.of(new Candidate("12", "vpn keeps dropping")))).singleElement()
                .satisfies(s -> assertThat(s.score()).isEqualTo(0.71));
        server.verify();
    }

    @Test
    void similarWithNoCandidatesDoesNotCallMl() {
        assertThat(client.similar("x", List.of())).isEmpty();
        server.verify();
    }

    /**
     * Regression (found in the live demo): the JDK client's default HTTP/2 cleartext upgrade is rejected by uvicorn,
     * which made every classification fail and routing fall back to LEGACY. The real client must speak plain HTTP/1.1.
     */
    @Test
    void realClientSpeaksPlainHttp11WithoutAnH2cUpgrade() throws Exception {
        try (java.net.ServerSocket socket = new java.net.ServerSocket(0)) {
            java.util.concurrent.CompletableFuture<String> request = java.util.concurrent.CompletableFuture.supplyAsync(() -> {
                try (java.net.Socket s = socket.accept()) {
                    java.io.BufferedReader in = new java.io.BufferedReader(new java.io.InputStreamReader(s.getInputStream()));
                    StringBuilder head = new StringBuilder();
                    int contentLength = 0;
                    for (String line; (line = in.readLine()) != null && !line.isEmpty(); ) {
                        head.append(line).append('\n');
                        if (line.toLowerCase().startsWith("content-length:")) {
                            contentLength = Integer.parseInt(line.substring(15).trim());
                        }
                    }
                    in.skip(contentLength);
                    byte[] body = CLASSIFY.getBytes(java.nio.charset.StandardCharsets.UTF_8);
                    s.getOutputStream().write(("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: " + body.length
                            + "\r\nConnection: close\r\n\r\n").getBytes(java.nio.charset.StandardCharsets.US_ASCII));
                    s.getOutputStream().write(body);
                    s.getOutputStream().flush();
                    return head.toString();
                } catch (java.io.IOException e) {
                    throw new java.io.UncheckedIOException(e);
                }
            });
            MlProperties props = new MlProperties("http://localhost:" + socket.getLocalPort(), Duration.ofMillis(500), Duration.ofSeconds(2));
            HttpMlClient real = new HttpMlClient(HttpMlClient.restClient(RestClient.builder(), props), breaker,
                    Retry.of("none", RetryConfig.custom().maxAttempts(1).build()), meters);
            assertThat(real.classify("AnyConnect stuck")).isPresent();
            String head = request.get(5, java.util.concurrent.TimeUnit.SECONDS);
            assertThat(head).startsWith("POST /v1/classify HTTP/1.1");
            assertThat(head.toLowerCase()).doesNotContain("upgrade:").doesNotContain("http2-settings");
        }
    }

    @Test
    void modelInfoParsesThresholdsAndPriors() {
        server.expect(once(), requestTo("http://ml/v1/model")).andRespond(withSuccess("""
                {"modelVersion":"m1","intents":["vpn_mfa"],"thresholds":{"vpn_mfa":0.99},"classPriors":{"vpn_mfa":0.015},
                 "evaluation":{"accuracy":0.946}}""", MediaType.APPLICATION_JSON));
        assertThat(client.model()).hasValueSatisfying(m -> {
            assertThat(m.thresholds()).containsEntry("vpn_mfa", 0.99);
            assertThat(m.classPriors()).containsKey("vpn_mfa");
        });
    }
}
