package io.zerohop.triage.ml;

import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.retry.Retry;
import io.micrometer.core.instrument.MeterRegistry;
import io.zerohop.triage.ml.dto.AnalyzeResult;
import io.zerohop.triage.ml.dto.Candidate;
import io.zerohop.triage.ml.dto.Classification;
import io.zerohop.triage.ml.dto.KbArticle;
import io.zerohop.triage.ml.dto.ModelInfo;
import io.zerohop.triage.ml.dto.Similarity;
import java.net.http.HttpClient;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.function.Supplier;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

/**
 * RestClient to ml-service: connect timeout 300 ms, read timeout 800 ms, circuit breaker "ml" on every call
 * (50% failures over 20 calls opens it for 30 s) and one retry for /v1/classify and /v1/analyze. Fallback = empty.
 */
public class HttpMlClient implements MlClient {
    private static final Logger log = LoggerFactory.getLogger(HttpMlClient.class);

    private final RestClient http;
    private final CircuitBreaker breaker;
    private final Retry retry;
    private final MeterRegistry meters;

    public HttpMlClient(RestClient http, CircuitBreaker breaker, Retry retry, MeterRegistry meters) {
        this.http = http;
        this.breaker = breaker;
        this.retry = retry;
        this.meters = meters;
    }

    public static RestClient restClient(RestClient.Builder builder, MlProperties props) {
        // HTTP/1.1: the default h2c upgrade is rejected by uvicorn ("Invalid HTTP request"), which silently forced LEGACY.
        HttpClient.Builder client = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1).connectTimeout(props.connectTimeout());
        // Internal TLS with a platform CA (e.g. Vercel service bindings): trust the bundle Node/Python would trust.
        if (props.baseUrl().startsWith("https:")) {
            ExtraCaTrust.fromEnvironment().ifPresent(client::sslContext);
        }
        HttpClient jdk = client.build();
        JdkClientHttpRequestFactory factory = new JdkClientHttpRequestFactory(jdk);
        factory.setReadTimeout(props.readTimeout());
        org.slf4j.LoggerFactory.getLogger(HttpMlClient.class).info("ml-service at {} (connect {}, read {})", props.baseUrl(),
                props.connectTimeout(), props.readTimeout());
        return builder.baseUrl(props.baseUrl()).requestFactory(factory).build();
    }

    record ClassifyBody(String text) {
    }

    record SimilarBody(String text, List<Candidate> candidates) {
    }

    record KbBody(String text, Map<String, Double> intentProbs, int k) {
    }

    record AnalyzeBody(String text, List<Candidate> candidates, int k) {
    }

    @Override
    public Optional<Classification> classify(String text) {
        Supplier<Classification> call = () -> http.post().uri("/v1/classify").contentType(MediaType.APPLICATION_JSON)
                .body(new ClassifyBody(text)).retrieve().body(Classification.class);
        Supplier<Classification> guarded = Retry.decorateSupplier(retry, CircuitBreaker.decorateSupplier(breaker, call));
        return run("classify", guarded).map(Optional::ofNullable).orElse(Optional.empty());
    }

    @Override
    public Optional<AnalyzeResult> analyze(String text, List<Candidate> candidates, int k) {
        Supplier<AnalyzeResult> call = () -> http.post().uri("/v1/analyze").contentType(MediaType.APPLICATION_JSON)
                .body(new AnalyzeBody(text, candidates, k)).retrieve().body(AnalyzeResult.class);
        Supplier<AnalyzeResult> guarded = Retry.decorateSupplier(retry, CircuitBreaker.decorateSupplier(breaker, call));
        return run("analyze", guarded).filter(r -> r.classification() != null);
    }

    @Override
    public List<KbArticle> searchKb(String text, Map<String, Double> intentProbs, int k) {
        Supplier<KbArticle[]> call = () -> http.post().uri("/v1/kb/search").contentType(MediaType.APPLICATION_JSON)
                .body(new KbBody(text, intentProbs, k)).retrieve().body(KbArticle[].class);
        return run("kb", CircuitBreaker.decorateSupplier(breaker, call)).map(a -> List.of(a)).orElse(List.of());
    }

    @Override
    public List<Similarity> similar(String text, List<Candidate> candidates) {
        if (candidates.isEmpty()) {
            return List.of();
        }
        Supplier<Similarity[]> call = () -> http.post().uri("/v1/similar").contentType(MediaType.APPLICATION_JSON)
                .body(new SimilarBody(text, candidates)).retrieve().body(Similarity[].class);
        return run("similar", CircuitBreaker.decorateSupplier(breaker, call)).map(Arrays::asList).orElse(List.of());
    }

    @Override
    public Optional<ModelInfo> model() {
        Supplier<ModelInfo> call = () -> http.get().uri("/v1/model").retrieve().body(ModelInfo.class);
        return run("model", CircuitBreaker.decorateSupplier(breaker, call));
    }

    @Override
    public boolean available() {
        return breaker.getState() != CircuitBreaker.State.OPEN && breaker.getState() != CircuitBreaker.State.FORCED_OPEN;
    }

    private <T> Optional<T> run(String endpoint, Supplier<T> guarded) {
        try {
            return Optional.ofNullable(guarded.get());
        } catch (RuntimeException e) {
            meters.counter("zerohop.ml.fallback", "endpoint", endpoint).increment();
            Throwable root = e;
            while (root.getCause() != null && root.getCause() != root) {
                root = root.getCause();
            }
            log.warn("ml-service {} unavailable ({}: {}): falling back", endpoint, e.getClass().getSimpleName(), root.getMessage());
            return Optional.empty();
        }
    }
}
