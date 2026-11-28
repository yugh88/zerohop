package io.zerohop.triage.config;

import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.TopicBuilder;

/** Kafka topic for ticket events (6 partitions, key = ticketId). Only with zerohop.kafka.enabled=true (profile kafka). */
@Configuration
@ConditionalOnProperty(name = "zerohop.kafka.enabled", havingValue = "true")
public class KafkaConfig {
    @Bean
    NewTopic ticketEvents(@Value("${zerohop.kafka.topic}") String topic) {
        return TopicBuilder.name(topic).partitions(6).replicas(1).build();
    }
}
