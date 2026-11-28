package io.zerohop.triage.support;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyMap;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;

import io.zerohop.triage.ml.MlClient;
import io.zerohop.triage.ml.dto.Classification;
import io.zerohop.triage.people.Person;
import io.zerohop.triage.people.PersonRepository;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

/** One shared Spring context (H2, ml-service mocked, movable clock) for service-level tests. */
@SpringBootTest
@ActiveProfiles("test")
@Import(TestClockConfig.class)
public abstract class ServiceTestBase {
    @MockBean
    protected MlClient ml;
    @Autowired
    protected JdbcTemplate jdbc;
    @Autowired
    protected PersonRepository people;
    @Autowired
    protected MutableClock clock;

    @BeforeEach
    void resetWorld() {
        clock.reset();
        TestData.reset(jdbc);
        when(ml.classify(anyString())).thenReturn(Optional.empty());
        when(ml.searchKb(anyString(), anyMap(), anyInt())).thenReturn(List.of());
        when(ml.similar(anyString(), any())).thenReturn(List.of());
        when(ml.model()).thenReturn(Optional.empty());
        when(ml.available()).thenReturn(true);
    }

    protected void classifyAs(Classification c) {
        when(ml.classify(anyString())).thenReturn(Optional.of(c));
    }

    protected Person person(String id) {
        return people.findById(id).orElseThrow();
    }

    protected int count(String sql, Object... args) {
        Integer n = jdbc.queryForObject(sql, Integer.class, args);
        return n == null ? 0 : n;
    }
}
