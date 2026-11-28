package io.zerohop.triage.events;

import java.util.concurrent.TimeUnit;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

/** Publishes relayed events to in-process listeners and, when enabled, to Kafka (key = ticketId keeps per-ticket order). */
@Component
public class DomainEventPublisher {
    private final ApplicationEventPublisher local;
    private final ObjectProvider<KafkaTemplate<String, String>> kafka;
    private final boolean kafkaEnabled;
    private final String topic;

    public DomainEventPublisher(ApplicationEventPublisher local, ObjectProvider<KafkaTemplate<String, String>> kafka,
                                @Value("${zerohop.kafka.enabled}") boolean kafkaEnabled, @Value("${zerohop.kafka.topic}") String topic) {
        this.local = local;
        this.kafka = kafka;
        this.kafkaEnabled = kafkaEnabled;
        this.topic = topic;
    }

    public void publish(OutboxMessage m) throws Exception {
        if (kafkaEnabled) {
            kafka.getObject().send(topic, String.valueOf(m.aggregateId()), m.payload()).get(10, TimeUnit.SECONDS);
        }
        local.publishEvent(new TicketEventPublished(m.eventId(), m.aggregateId(), m.type(), m.payload()));
    }

    public boolean kafkaEnabled() {
        return kafkaEnabled;
    }
}
