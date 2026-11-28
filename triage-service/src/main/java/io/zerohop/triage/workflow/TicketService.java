package io.zerohop.triage.workflow;

import io.micrometer.core.instrument.MeterRegistry;
import io.zerohop.triage.common.ApiException;
import io.zerohop.triage.common.Json;
import io.zerohop.triage.diagnostics.DiagnosticsResult;
import io.zerohop.triage.diagnostics.DiagnosticsService;
import io.zerohop.triage.diagnostics.RoutingCorrection;
import io.zerohop.triage.events.EventRecorder;
import io.zerohop.triage.intake.Evaluation;
import io.zerohop.triage.intake.RoutingEvaluator;
import io.zerohop.triage.ml.dto.Classification;
import io.zerohop.triage.people.Directory;
import io.zerohop.triage.people.Person;
import io.zerohop.triage.routing.Arm;
import io.zerohop.triage.routing.Decision;
import io.zerohop.triage.routing.DecisionType;
import io.zerohop.triage.taxonomy.FieldDef;
import io.zerohop.triage.taxonomy.Intent;
import io.zerohop.triage.taxonomy.Taxonomy;
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Ticket creation (docs/08 section 5.2) and every action of section 5.3. */
@Service
public class TicketService {
    public record Created(TicketView ticket, boolean existing) {
    }

    static final int RULE_PRIORITY = 1;
    static final int DEFAULT_PRIORITY = 3;

    private final TicketRepository tickets;
    private final RerouteFeedbackRepository feedback;
    private final EventRecorder events;
    private final TicketViews views;
    private final TicketPermissions permissions;
    private final RoutingEvaluator evaluator;
    private final DiagnosticsService diagnostics;
    private final AssignmentService assignment;
    private final ObjectProvider<ApprovalGateway> approvals;
    private final Directory directory;
    private final Taxonomy taxonomy;
    private final MeterRegistry meters;
    private final Clock clock;

    public TicketService(TicketRepository tickets, RerouteFeedbackRepository feedback, EventRecorder events, TicketViews views,
                         TicketPermissions permissions, RoutingEvaluator evaluator, DiagnosticsService diagnostics,
                         AssignmentService assignment, ObjectProvider<ApprovalGateway> approvals, Directory directory, Taxonomy taxonomy,
                         MeterRegistry meters, Clock clock) {
        this.tickets = tickets;
        this.feedback = feedback;
        this.events = events;
        this.views = views;
        this.permissions = permissions;
        this.evaluator = evaluator;
        this.diagnostics = diagnostics;
        this.assignment = assignment;
        this.approvals = approvals;
        this.directory = directory;
        this.taxonomy = taxonomy;
        this.meters = meters;
        this.clock = clock;
    }

    // ------------------------------------------------------------------ create

    @Transactional
    public Created create(Person requester, CreateTicketRequest req, String idempotencyKey) {
        if (idempotencyKey != null) {
            Optional<Ticket> existing = tickets.findByIdempotencyKey(idempotencyKey);
            if (existing.isPresent()) {
                if (!existing.get().getRequesterId().equals(requester.getId())) {
                    throw ApiException.conflict("Idempotency-Key already used");
                }
                return new Created(views.view(existing.get(), requester), true);
            }
        }
        // 1. Always re-run the policy on the server: the client's view of the decision is never trusted.
        Evaluation eval = evaluator.reevaluate(requester, req.text(), blankToNull(req.selectedCategory()), blankToNull(req.analysisId()));
        Decision decision = eval.decision();
        if (decision.type() == DecisionType.ASK) {
            String chosen = blankToNull(req.confirmedIntent());
            if (chosen == null) {
                throw ApiException.invalidFields(Map.of("confirmedIntent", "Choose the option closest to your situation"));
            }
            try {
                decision = evaluator.confirm(decision, chosen);
            } catch (IllegalArgumentException e) {
                throw ApiException.invalidFields(Map.of("confirmedIntent", "Not one of the offered options"));
            }
        }
        Intent intent = (decision.type() == DecisionType.AUTO || decision.type() == DecisionType.DISAMBIGUATED)
                ? taxonomy.intent(decision.intent()) : null;
        // 2. Diagnostics (treatment arm only, read-only) run before validation: intake shows a correction up front, so the
        //    employee may already have answered the corrected intent's fields (e.g. VPN profile and business reason).
        Optional<DiagnosticsResult> diag = eval.arm() == Arm.TREATMENT && intent != null
                ? diagnostics.run(intent.key(), requester.getId()) : Optional.empty();
        Intent corrected = diag.flatMap(DiagnosticsResult::correction).map(c -> taxonomy.intent(c.toIntent())).orElse(null);
        // 3. Required fields: of the corrected intent when the employee answered them, otherwise of the decided intent
        Map<String, Object> fields = Map.of();
        if (intent != null) {
            FieldValidator.Result v = FieldValidator.validate(corrected != null ? corrected : intent, req.fields());
            if (corrected != null && !v.errors().isEmpty()) {
                FieldValidator.Result decidedOnly = FieldValidator.validate(intent, req.fields());
                if (decidedOnly.errors().isEmpty()) {
                    v = decidedOnly; // older clients: the corrected intent's fields are pre-filled later
                }
            }
            if (!v.errors().isEmpty()) {
                throw ApiException.invalidFields(v.errors());
            }
            fields = v.clean();
        }
        Instant now = clock.instant();
        String selected = taxonomy.categoryOrFallback(req.selectedCategory());
        Ticket t = new Ticket(requester.getId(), req.text().trim(), selected, eval.arm(), now);
        t.setIdempotencyKey(idempotencyKey);
        t.setIntent(intent == null ? null : intent.key());
        t.setCategory(intent == null ? selected : intent.category());
        t.setTeam(decision.team());
        t.setPilot(decision.inPilot() || taxonomy.isPilotCategory(t.getCategory()));
        t.setPrivileged(intent != null && intent.privileged());
        t.setRoutingDecision(decision.type().db());
        t.setPriority(decision.type() == DecisionType.RULE ? RULE_PRIORITY : DEFAULT_PRIORITY);
        t.setSlaDueAt(now.plus(SlaPolicy.target(t.getPriority())));
        t.setFields(fields);
        Map<String, Object> prediction = new LinkedHashMap<>(prediction(eval.classification()));
        prediction.put("decision", decision.type().name());
        prediction.put("reason", decision.reason());
        prediction.put("options", decision.options());
        t.setPrediction(prediction);
        // Status from the decision
        t.setStatus(decision.type() == DecisionType.TRIAGE ? TicketStatus.TRIAGE : TicketStatus.QUEUED);
        tickets.save(t);

        events.record(t, requester.getId(), "created", mapOf("selectedCategory", selected, "analysisId", eval.analysisId()));
        eval.classification().ifPresent(c -> events.record(t, EventRecorder.SYSTEM, "classified",
                mapOf("intent", c.intent(), "confidence", c.confidence(), "threshold", c.threshold(), "modelVersion", c.modelVersion())));
        events.record(t, EventRecorder.SYSTEM, "routed", mapOf("team", t.getTeam(), "intent", t.getIntent(),
                "decision", decision.type().db(), "reason", decision.reason(), "options", decision.options()));

        // 4. Attach diagnostics; a correction changes the intent (and team)
        diag.ifPresent(d -> attachDiagnostics(t, d));
        // 5. Privileged intent in the treatment arm -> pre-checked approval request
        Intent finalIntent = taxonomy.findIntent(t.getIntent()).orElse(null);
        if (eval.arm() == Arm.TREATMENT && finalIntent != null && finalIntent.needsApproval() && approvals.getIfAvailable() != null) {
            approvals.getObject().request(t, requester);
        }
        if (t.getStatus() == TicketStatus.QUEUED) {
            assign(t);
        }
        meters.counter("zerohop.routing.decisions", "decision", decision.type().db(), "category", t.getCategory()).increment();
        tickets.saveAndFlush(t); // so the returned version is the committed one
        return new Created(views.view(t, requester), false);
    }

    private void attachDiagnostics(Ticket t, DiagnosticsResult d) {
        t.setDiagnostics(Json.convert(d.toMap(), Map.class));
        events.record(t, EventRecorder.SYSTEM, "diagnostics_attached", mapOf("source", d.source(),
                "findings", d.findings().stream().map(f -> f.message()).toList()));
        if (d.correction().isEmpty()) {
            return;
        }
        RoutingCorrection c = d.correction().get();
        Intent to = taxonomy.intent(c.toIntent());
        List<String> prefilled = prefillRequiredFields(t, to);
        t.setIntent(to.key());
        t.setCategory(to.category());
        t.setTeam(to.team());
        t.setPrivileged(to.privileged());
        events.record(t, EventRecorder.SYSTEM, "intent_corrected", mapOf("from", c.fromIntent(), "to", c.toIntent(),
                "finding", c.finding(), "evidence", c.evidence(), "team", to.team(), "prefilled", prefilled));
    }

    /**
     * The employee answered the fields of the intent they were routed to. When diagnostics change the intent, its
     * required fields are pre-filled (first option / the ticket text) so the request can proceed; the event lists them.
     */
    private static List<String> prefillRequiredFields(Ticket t, Intent to) {
        Map<String, Object> fields = new LinkedHashMap<>(t.getFields());
        List<String> prefilled = new ArrayList<>();
        for (FieldDef f : to.fields()) {
            if (!f.required() || fields.containsKey(f.key())) {
                continue;
            }
            if ("select".equals(f.kind()) && !f.options().isEmpty()) {
                fields.put(f.key(), f.options().get(0));
                prefilled.add(f.key());
            } else if ("text".equals(f.kind())) {
                fields.put(f.key(), t.getText());
                prefilled.add(f.key());
            }
        }
        t.setFields(fields);
        return prefilled;
    }

    private void assign(Ticket t) {
        assignment.assign(t).ifPresent(a -> events.record(t, EventRecorder.SYSTEM, "assigned", Map.of("assigneeId", a)));
    }

    /** The employee's guided fix worked: a SELF_RESOLVED ticket so self-service counts in M1/M5. */
    @Transactional
    public TicketView createSelfResolved(Person requester, String text, String selectedCategory, Arm arm, Optional<Classification> c,
                                         String intentKey, String articleId, String analysisId) {
        String key = "self-" + analysisId;
        Optional<Ticket> existing = tickets.findByIdempotencyKey(key);
        if (existing.isPresent()) {
            return views.view(existing.get(), requester);
        }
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
        t.setIdempotencyKey(key);
        tickets.save(t);
        events.record(t, requester.getId(), "created", mapOf("selectedCategory", t.getSelectedCategory(), "analysisId", analysisId));
        c.ifPresent(cl -> events.record(t, EventRecorder.SYSTEM, "classified",
                mapOf("intent", cl.intent(), "confidence", cl.confidence(), "modelVersion", cl.modelVersion())));
        events.record(t, requester.getId(), "self_resolved", Map.of("articleId", articleId, "intent", intent.key()));
        meters.counter("zerohop.routing.decisions", "decision", "self_service", "category", t.getCategory()).increment();
        tickets.saveAndFlush(t);
        return views.view(t, requester);
    }

    // ------------------------------------------------------------------ read

    @Transactional(readOnly = true)
    public TicketView get(long id, Person viewer) {
        Ticket t = tickets.findById(id).orElseThrow(() -> ApiException.notFound("Ticket " + id));
        if (!permissions.canView(t, viewer)) {
            throw ApiException.forbidden("You can only see your own tickets or your team's");
        }
        return views.view(t, viewer);
    }

    // ------------------------------------------------------------------ actions

    @Transactional
    public TicketView act(long id, String actionPath, ActionRequest body, Person actor) {
        TicketAction action = TicketAction.fromPath(actionPath).orElseThrow(() -> ApiException.notFound("Action " + actionPath));
        Ticket t = tickets.findById(id).orElseThrow(() -> ApiException.notFound("Ticket " + id));
        if (!permissions.canView(t, actor)) {
            throw ApiException.forbidden("You can only act on your own tickets or your team's");
        }
        if (body == null || body.version() == null) {
            throw ApiException.invalidFields(Map.of("version", "required"));
        }
        if (body.version() != t.getVersion()) {
            throw ApiException.conflict("This ticket changed. Reload and try again.");
        }
        if (!permissions.hasRoleFor(action, t, actor)) {
            throw ApiException.forbidden("You can't " + action.path() + " this ticket");
        }
        if (!permissions.statusAllows(action, t)) {
            throw ApiException.conflict("Can't " + action.path() + " a ticket that is " + t.getStatus().db());
        }
        Instant now = clock.instant();
        switch (action) {
            case CLAIM -> claim(t, actor, now);
            case REQUEST_INFO -> {
                String msg = required(body.message(), "message");
                StateMachine.transition(t, TicketStatus.AWAITING_EMPLOYEE);
                events.record(t, actor.getId(), "info_requested", Map.of("message", msg));
            }
            case REPLY -> {
                String msg = required(body.message(), "message");
                StateMachine.transition(t, t.getAssigneeId() != null ? TicketStatus.IN_PROGRESS : TicketStatus.QUEUED);
                events.record(t, actor.getId(), "replied", Map.of("message", msg));
            }
            case COMMENT -> events.record(t, actor.getId(), "commented", Map.of("message", required(body.message(), "message")));
            case TRIAGE -> triage(t, body, actor);
            case REROUTE -> reroute(t, body, actor);
            case RESOLVE -> {
                String resolution = required(body.resolution(), "resolution");
                StateMachine.transition(t, TicketStatus.RESOLVED);
                if (t.getAssigneeId() == null) {
                    t.setAssigneeId(actor.getId());
                }
                t.setResolvedAt(now);
                t.setOutcome("resolved");
                events.record(t, actor.getId(), "resolved", Map.of("resolution", resolution));
            }
            case CONFIRM -> {
                if (body.csat() != null && (body.csat() < 1 || body.csat() > 5)) {
                    throw ApiException.invalidFields(Map.of("csat", "Rate from 1 to 5"));
                }
                StateMachine.transition(t, TicketStatus.CLOSED);
                t.setClosedAt(now);
                t.setCsat(body.csat());
                events.record(t, actor.getId(), "confirmed", mapOf("csat", body.csat()));
            }
            case REOPEN -> {
                String reason = required(body.reason(), "reason");
                reopen(t);
                events.record(t, actor.getId(), "reopened", Map.of("reason", reason));
            }
            case CANCEL -> {
                boolean awaitingApproval = t.getStatus() == TicketStatus.AWAITING_APPROVAL;
                StateMachine.transition(t, TicketStatus.CANCELLED);
                t.setOutcome("cancelled");
                if (awaitingApproval && approvals.getIfAvailable() != null) {
                    approvals.getObject().cancel(t, actor);
                }
                events.record(t, actor.getId(), "cancelled", Map.of());
            }
        }
        t.touch(now);
        tickets.saveAndFlush(t);
        return views.view(t, actor);
    }

    private void claim(Ticket t, Person actor, Instant now) {
        StateMachine.transition(t, TicketStatus.IN_PROGRESS);
        t.setAssigneeId(actor.getId());
        if (t.getFirstAssignedAt() == null) {
            t.setFirstAssignedAt(now);
        }
        events.record(t, actor.getId(), "claimed", Map.of("assigneeId", actor.getId()));
    }

    private void triage(Ticket t, ActionRequest body, Person actor) {
        String intentKey = required(body.intent(), "intent");
        Intent intent = taxonomy.findIntent(intentKey).orElseThrow(() -> ApiException.invalidFields(Map.of("intent", "Unknown intent")));
        String fromTeam = t.getTeam();
        String suggestion = Objects.toString(t.getPrediction().get("intent"), null);
        feedback.save(new RerouteFeedback(t.getId(), clock.instant(), actor.getId(), fromTeam, intent.team(), suggestion, intent.key(),
                "triaged", t.getText(), t.getRoutingDecision(), confidence(t)));
        t.setIntent(intent.key());
        t.setCategory(intent.category());
        t.setTeam(intent.team());
        t.setPrivileged(intent.privileged());
        t.setPilot(t.isPilot() || intent.pilot());
        if (t.getArm() == Arm.TREATMENT && intent.needsApproval() && approvals.getIfAvailable() != null) {
            events.record(t, actor.getId(), "triaged", mapOf("intent", intent.key(), "team", intent.team(), "suggestion", suggestion));
            approvals.getObject().request(t, requesterOf(t));
        } else {
            StateMachine.transition(t, TicketStatus.QUEUED);
            events.record(t, actor.getId(), "triaged", mapOf("intent", intent.key(), "team", intent.team(), "suggestion", suggestion));
            assign(t);
        }
    }

    private void reroute(Ticket t, ActionRequest body, Person actor) {
        Map<String, String> errors = new LinkedHashMap<>();
        String toIntent = blankToNull(body.toIntent());
        String toTeam = blankToNull(body.toTeam());
        Intent intent = null;
        if (toIntent != null) {
            intent = taxonomy.findIntent(toIntent).orElse(null);
            if (intent == null) {
                errors.put("toIntent", "Unknown intent");
            } else if (toTeam == null) {
                toTeam = intent.team();
            } else if (!intent.team().equals(toTeam)) {
                errors.put("toIntent", "That intent belongs to " + taxonomy.team(intent.team()).label());
            }
        }
        if (toTeam == null) {
            errors.put("toTeam", "Choose the team that should own this");
        } else if (!taxonomy.hasTeam(toTeam)) {
            errors.put("toTeam", "Unknown team");
        } else if (toTeam.equals(t.getTeam()) && (toIntent == null || toIntent.equals(t.getIntent()))) {
            errors.put("toTeam", "The ticket is already with this team");
        }
        String reason = blankToNull(body.reason());
        if (reason == null) {
            errors.put("reason", "A reason is required");
        } else if (!taxonomy.isRerouteReason(reason)) {
            errors.put("reason", "Unknown reason");
        }
        if (!errors.isEmpty()) {
            throw ApiException.invalidFields(errors);
        }
        String fromTeam = t.getTeam();
        String fromIntent = t.getIntent();
        feedback.save(new RerouteFeedback(t.getId(), clock.instant(), actor.getId(), fromTeam, toTeam, fromIntent,
                intent == null ? fromIntent : intent.key(), reason, t.getText(), t.getRoutingDecision(), confidence(t)));
        t.incrementRerouteCount();
        t.setTeam(toTeam);
        t.setAssigneeId(null);
        if (intent != null) {
            t.setIntent(intent.key());
            t.setCategory(intent.category());
            t.setPrivileged(intent.privileged());
            t.setPilot(t.isPilot() || intent.pilot());
        }
        StateMachine.transition(t, TicketStatus.QUEUED);
        events.record(t, actor.getId(), "rerouted", mapOf("fromTeam", fromTeam, "toTeam", toTeam, "fromIntent", fromIntent,
                "toIntent", t.getIntent(), "reason", reason, "note", blankToNull(body.note())));
        meters.counter("zerohop.reroutes", "reason", reason).increment();
        if (t.getArm() == Arm.TREATMENT && intent != null && intent.needsApproval() && approvals.getIfAvailable() != null) {
            approvals.getObject().request(t, requesterOf(t));
        }
    }

    private void reopen(Ticket t) {
        StateMachine.transition(t, TicketStatus.QUEUED);
        t.incrementReopenCount();
        t.setResolvedAt(null);
        t.setClosedAt(null);
        t.setOutcome(null);
    }

    // ------------------------------------------------------------------ follow-ups (repeat contacts)

    @Transactional
    public TicketView followup(long id, FollowupRequest req, Person actor) {
        Ticket t = tickets.findById(id).orElseThrow(() -> ApiException.notFound("Ticket " + id));
        if (!t.getRequesterId().equals(actor.getId())) {
            throw ApiException.forbidden("Only the requester can add to this ticket");
        }
        if (!(t.isOpen() || t.getStatus() == TicketStatus.RESOLVED)) {
            throw ApiException.conflict("This ticket is " + t.getStatus().db() + "; raise a new request instead");
        }
        t.incrementDuplicateCount();
        boolean reopened = t.getStatus() == TicketStatus.RESOLVED;
        if (reopened) {
            StateMachine.transition(t, TicketStatus.QUEUED);
            t.setResolvedAt(null);
            t.setOutcome(null);
        }
        events.record(t, actor.getId(), "followup", mapOf("text", req.text().trim(), "reopened", reopened));
        t.touch(clock.instant());
        tickets.saveAndFlush(t);
        return views.view(t, actor);
    }

    // ------------------------------------------------------------------ helpers

    private Person requesterOf(Ticket t) {
        return directory.find(t.getRequesterId())
                .orElseThrow(() -> new IllegalStateException("Requester " + t.getRequesterId() + " missing from directory"));
    }

    private static Double confidence(Ticket t) {
        Object c = t.getPrediction().get("confidence");
        return c instanceof Number n ? n.doubleValue() : null;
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
        p.put("top", Json.convert(cl.top(), List.class));
        p.put("explanation", Json.convert(cl.explanation(), List.class));
        p.put("modelVersion", cl.modelVersion());
        return p;
    }

    private static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw ApiException.invalidFields(Map.of(field, "required"));
        }
        return value.trim();
    }

    private static String blankToNull(String s) {
        return s == null || s.isBlank() ? null : s.trim();
    }

    /** Map.of that tolerates null values (they are dropped). */
    static Map<String, Object> mapOf(Object... kv) {
        Map<String, Object> m = new LinkedHashMap<>();
        for (int i = 0; i < kv.length; i += 2) {
            if (kv[i + 1] != null) {
                m.put((String) kv[i], kv[i + 1]);
            }
        }
        return m;
    }
}
