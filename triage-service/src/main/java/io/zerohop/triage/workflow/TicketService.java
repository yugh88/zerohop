package io.zerohop.triage.workflow;

import io.zerohop.triage.common.Json;
import io.zerohop.triage.events.EventRecorder;
import io.zerohop.triage.ml.dto.Classification;
import io.zerohop.triage.people.Person;
import io.zerohop.triage.routing.Arm;
import io.zerohop.triage.taxonomy.Intent;
import io.zerohop.triage.taxonomy.Taxonomy;
import java.time.Clock;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TicketService {
    private final TicketRepository tickets;
    private final EventRecorder events;
    private final TicketViews views;
    private final Taxonomy taxonomy;
    private final Clock clock;

    public TicketService(TicketRepository tickets, EventRecorder events, TicketViews views, Taxonomy taxonomy, Clock clock) {
        this.tickets = tickets;
        this.events = events;
        this.views = views;
        this.taxonomy = taxonomy;
        this.clock = clock;
    }

    /** The employee's guided fix worked: a SELF_RESOLVED ticket so self-service counts in M1/M5. */
    @Transactional
    public TicketView createSelfResolved(Person requester, String text, String selectedCategory, Arm arm, Optional<Classification> c,
                                         String intentKey, String articleId, String analysisId) {
        Instant now = clock.instant();
        Intent intent = taxonomy.intent(intentKey);
        Ticket t = new Ticket(requester.getId(), text, taxonomy.categoryOrFallback(selectedCategory), arm, now);
        t.setIntent(intent.key());
        t.setCategory(intent.category());
        t.setTeam(intent.team());
        t.setStatus(TicketStatus.SELF_RESOLVED);
        t.setPilot(intent.pilot() || taxonomy.isPilotCategory(selectedCategory));
        t.setPrivileged(intent.privileged());
        t.setRoutingDecision("self_service");
        t.setPrediction(prediction(c));
        t.setResolvedAt(now);
        t.setOutcome("self_resolved");
        t.setIdempotencyKey("self-" + analysisId);
        Optional<Ticket> existing = tickets.findByIdempotencyKey(t.getIdempotencyKey());
        if (existing.isPresent()) {
            return views.view(existing.get(), requester);
        }
        tickets.save(t);
        events.record(t, requester.getId(), "created", Map.of("selectedCategory", t.getSelectedCategory(), "analysisId", analysisId));
        c.ifPresent(cl -> events.record(t, EventRecorder.SYSTEM, "classified", t.getPrediction()));
        events.record(t, requester.getId(), "self_resolved", Map.of("articleId", articleId, "intent", intent.key()));
        return views.view(t, requester);
    }

    static Map<String, Object> prediction(Optional<Classification> c) {
        if (c.isEmpty()) {
            return Map.of();
        }
        Classification cl = c.get();
        Map<String, Object> p = new LinkedHashMap<>();
        p.put("intent", cl.intent());
        p.put("confidence", cl.confidence());
        p.put("threshold", cl.threshold());
        p.put("evidenceTokens", cl.evidenceTokens());
        p.put("top", Json.convert(cl.top(), java.util.List.class));
        p.put("explanation", Json.convert(cl.explanation(), java.util.List.class));
        p.put("modelVersion", cl.modelVersion());
        return p;
    }
}
