package io.zerohop.triage.intake;

import static io.zerohop.triage.support.TestData.ANANYA;
import static io.zerohop.triage.support.TestData.TESSA;
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.client.ExpectedCount.once;
import static org.springframework.test.web.client.ExpectedCount.times;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withServerError;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import io.github.resilience4j.circuitbreaker.CircuitBreakerRegistry;
import io.github.resilience4j.retry.RetryRegistry;
import io.micrometer.core.instrument.MeterRegistry;
import io.zerohop.triage.ml.HttpMlClient;
import io.zerohop.triage.ml.MlClient;
import io.zerohop.triage.people.PersonRepository;
import io.zerohop.triage.routing.DecisionType;
import io.zerohop.triage.support.TestClockConfig;
import io.zerohop.triage.support.TestData;
import io.zerohop.triage.workflow.CreateTicketRequest;
import io.zerohop.triage.workflow.TicketService;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

/** The real HttpMlClient against a strict mock ml-service: any request not expected fails the test. */
@SpringBootTest
@ActiveProfiles("test")
@Import({TestClockConfig.class, MlRoundTripIT.Cfg.class})
class MlRoundTripIT {
    static final RestClient.Builder BUILDER = RestClient.builder();
    static final MockRestServiceServer SERVER = MockRestServiceServer.bindTo(BUILDER).build();

    static final String CLASSIFY = """
            {"intent":"vpn_connectivity","confidence":0.99,"threshold":0.85,"aboveThreshold":true,
             "top":[{"intent":"vpn_connectivity","p":0.99}],"conformalSet":["vpn_connectivity"],"evidenceTokens":4,
             "explanation":[{"term":"anyconnect","weight":0.4}],"modelVersion":"m","latencyMs":1.0}""";
    static final String ANALYZE = "{\"classification\":" + CLASSIFY + ",\"guidedFixes\":[],\"similar\":[]}";

    @TestConfiguration
    static class Cfg {
        @Bean
        @Primary
        MlClient strictMlClient(CircuitBreakerRegistry breakers, RetryRegistry retries, MeterRegistry meters) {
            return new HttpMlClient(BUILDER.baseUrl("http://ml-test").build(), breakers.circuitBreaker("ml-roundtrip-it"),
                    retries.retry("ml"), meters);
        }
    }

    @Autowired
    IntakeService intake;
    @Autowired
    TicketService tickets;
    @Autowired
    PersonRepository people;
    @Autowired
    JdbcTemplate jdbc;

    @BeforeEach
    void reset() {
        TestData.reset(jdbc);
        SERVER.reset();
    }

    @Test
    void intakeMakesExactlyOneMlRequestAndCreationReusesIt() {
        SERVER.expect(once(), requestTo("http://ml-test/v1/analyze"))
                .andRespond(withSuccess(ANALYZE, MediaType.APPLICATION_JSON));
        AnalyzeResponse a = intake.analyze(people.findById(TESSA).orElseThrow(), new AnalyzeRequest("AnyConnect stuck on connecting", null));
        SERVER.verify();
        assertThat(a.decision()).isEqualTo(DecisionType.AUTO);

        SERVER.reset(); // no expectations: creation with the same text must not call ml-service at all
        var t = tickets.create(people.findById(TESSA).orElseThrow(), new CreateTicketRequest("AnyConnect stuck on connecting", null, null,
                Map.of("network", "Office"), a.analysisId()), null).ticket();
        SERVER.verify();
        assertThat(t.routingDecision()).isEqualTo("auto");
    }

    @Test
    void editedTextAtCreationMakesOneClassifyCall() {
        SERVER.expect(once(), requestTo("http://ml-test/v1/analyze")).andRespond(withSuccess(ANALYZE, MediaType.APPLICATION_JSON));
        AnalyzeResponse a = intake.analyze(people.findById(TESSA).orElseThrow(), new AnalyzeRequest("AnyConnect stuck", null));
        SERVER.verify();
        SERVER.reset();
        SERVER.expect(once(), requestTo("http://ml-test/v1/classify")).andRespond(withSuccess(CLASSIFY, MediaType.APPLICATION_JSON));
        tickets.create(people.findById(TESSA).orElseThrow(), new CreateTicketRequest("AnyConnect stuck on connecting since 9am", null, null,
                Map.of("network", "Office"), a.analysisId()), null);
        SERVER.verify();
    }

    @Test
    void mlDownStillGivesLegacy() {
        SERVER.expect(times(2), requestTo("http://ml-test/v1/analyze")).andRespond(withServerError());
        AnalyzeResponse a = intake.analyze(people.findById(ANANYA).orElseThrow(), new AnalyzeRequest("VPN won't connect", null));
        SERVER.verify();
        assertThat(a.decision()).isEqualTo(DecisionType.LEGACY);
        assertThat(a.reason()).isEqualTo("ml_unavailable");
    }
}
