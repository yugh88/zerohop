package io.zerohop.triage.config;

import io.zerohop.triage.routing.DecisionPolicy;
import io.zerohop.triage.routing.ExperimentAssigner;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** Exposes the pure routing classes as beans (they have no Spring dependencies themselves). */
@Configuration
public class RoutingConfig {
    @Bean
    DecisionPolicy decisionPolicy() {
        return new DecisionPolicy();
    }

    @Bean
    ExperimentAssigner experimentAssigner(@Value("${zerohop.experiment.salt}") String salt) {
        return new ExperimentAssigner(salt);
    }
}
