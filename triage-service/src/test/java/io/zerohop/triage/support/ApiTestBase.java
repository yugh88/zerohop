package io.zerohop.triage.support;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyMap;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.zerohop.triage.ml.MlClient;
import io.zerohop.triage.ml.dto.AnalyzeResult;
import io.zerohop.triage.ml.dto.Classification;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.actuate.observability.AutoConfigureObservability;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;

/** HTTP-level tests with the demo header auth, H2 and ml-service mocked. */
@SpringBootTest
@AutoConfigureMockMvc
@AutoConfigureObservability(tracing = false)
@ActiveProfiles({"demo", "test"})
@Import(TestClockConfig.class)
public abstract class ApiTestBase {
    @Autowired
    protected MockMvc mvc;
    @Autowired
    protected ObjectMapper json;
    @Autowired
    protected JdbcTemplate jdbc;
    @Autowired
    protected MutableClock clock;
    @MockBean
    protected MlClient ml;

    @BeforeEach
    void resetWorld() {
        clock.reset();
        TestData.reset(jdbc);
        current = null;
        when(ml.classify(anyString())).thenReturn(Optional.empty());
        // /v1/analyze is composed from the same fixtures as classify, KB search and similarity.
        when(ml.analyze(anyString(), any(), anyInt())).thenAnswer(inv -> current == null ? Optional.empty()
                : Optional.of(new AnalyzeResult(current, ml.searchKb(inv.getArgument(0), java.util.Map.of(), inv.getArgument(2)),
                ml.similar(inv.getArgument(0), inv.getArgument(1)))));
        when(ml.searchKb(anyString(), anyMap(), anyInt())).thenReturn(List.of());
        when(ml.similar(anyString(), any())).thenReturn(List.of());
        when(ml.model()).thenReturn(Optional.empty());
        when(ml.available()).thenReturn(true);
    }

    /** The ML answer for any text (null = ml-service unavailable). */
    protected Classification current;

    protected void classifyAs(Classification c) {
        current = c;
        when(ml.classify(anyString())).thenReturn(Optional.ofNullable(c));
    }

    protected ResultActions postAs(String who, String url, Object body) throws Exception {
        return mvc.perform(post(url).header("X-Demo-User", who).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body)));
    }

    protected ResultActions getAs(String who, String url) throws Exception {
        return mvc.perform(get(url).header("X-Demo-User", who));
    }

    protected JsonNode body(ResultActions r) throws Exception {
        return json.readTree(r.andReturn().getResponse().getContentAsString());
    }

    protected int count(String sql, Object... args) {
        Integer n = jdbc.queryForObject(sql, Integer.class, args);
        return n == null ? 0 : n;
    }
}
