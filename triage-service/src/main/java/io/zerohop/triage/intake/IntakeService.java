package io.zerohop.triage.intake;

import io.zerohop.triage.common.ApiException;
import io.zerohop.triage.diagnostics.DiagnosticsResult;
import io.zerohop.triage.diagnostics.DiagnosticsService;
import io.zerohop.triage.diagnostics.Finding;
import io.zerohop.triage.ml.MlClient;
import io.zerohop.triage.ml.dto.AnalyzeResult;
import io.zerohop.triage.ml.dto.Classification;
import io.zerohop.triage.ml.dto.KbArticle;
import io.zerohop.triage.ml.dto.ScoredIntent;
import io.zerohop.triage.people.Directory;
import io.zerohop.triage.people.Person;
import io.zerohop.triage.routing.Arm;
import io.zerohop.triage.routing.Decision;
import io.zerohop.triage.routing.DecisionType;
import io.zerohop.triage.taxonomy.FieldDef;
import io.zerohop.triage.taxonomy.Intent;
import io.zerohop.triage.taxonomy.Taxonomy;
import io.zerohop.triage.workflow.Ticket;
import io.zerohop.triage.workflow.TicketService;
import io.zerohop.triage.workflow.TicketView;
import java.util.EnumSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import org.springframework.stereotype.Service;

/** Live analysis while the employee types (docs/08 section 6, doc 03 section 1). */
@Service
public class IntakeService {
    static final String QUESTION_PROMPT = "Which is closest to your situation?";
    static final int KB_CANDIDATES = 3;
    static final int MAX_FIXES = 2;
    static final double MIN_FIX_SCORE = 0.3;
    private static final Set<DecisionType> SHOWS_FIXES = EnumSet.of(DecisionType.AUTO, DecisionType.ASK, DecisionType.TRIAGE);

    private final RoutingEvaluator evaluator;
    private final MlClient ml;
    private final DuplicateDetector duplicates;
    private final Directory directory;
    private final Taxonomy taxonomy;
    private final TicketService tickets;
    private final DiagnosticsService diagnostics;

    public IntakeService(RoutingEvaluator evaluator, MlClient ml, DuplicateDetector duplicates, Directory directory, Taxonomy taxonomy,
                         TicketService tickets, DiagnosticsService diagnostics) {
        this.evaluator = evaluator;
        this.ml = ml;
        this.duplicates = duplicates;
        this.directory = directory;
        this.taxonomy = taxonomy;
        this.tickets = tickets;
        this.diagnostics = diagnostics;
    }

    public AnalyzeResponse analyze(Person requester, AnalyzeRequest req) {
        String selected = blankToNull(req.selectedCategory());
        // One ML round trip: duplicate candidates are looked up first and sent with the text (POST /v1/analyze).
        List<Ticket> recent = duplicates.candidates(requester.getId());
        Optional<AnalyzeResult> ml1 = ml.analyze(req.text(), DuplicateDetector.toCandidates(recent), KB_CANDIDATES);
        Optional<Classification> c = ml1.map(AnalyzeResult::classification);
        Evaluation e = evaluator.decideFresh(requester, req.text(), selected, c);
        Decision d = e.decision();
        if (e.arm() == Arm.CONTROL) {
            // Today's experience for a fair A/B: the prediction is stored server-side (shadow) but never shown.
            Evaluation stored = evaluator.store(requester, req.text(), selected, e, Map.of());
            return new AnalyzeResponse(stored.analysisId(), d.type(), d.reason(), e.arm(), false, e.mlAvailable(), null, null, null,
                    List.of(), false, null, List.of(), List.of(), null, Map.of());
        }
        // Read-only diagnostics up front (doc 04: collected automatically and shown to the employee).
        Optional<DiagnosticsResult> diag = d.type() == DecisionType.AUTO ? diagnostics.run(d.intent(), requester.getId()) : Optional.empty();
        Intent decided = d.type() == DecisionType.AUTO ? taxonomy.intent(d.intent()) : null;
        Intent routed = diag.flatMap(DiagnosticsResult::correction).map(x -> taxonomy.intent(x.toIntent())).orElse(decided);
        Set<String> considered = routed != null && routed != decided ? Set.of(routed.key()) : considered(d);
        List<KbArticle> fixes = SHOWS_FIXES.contains(d.type()) ? guidedFixes(ml1.get().guidedFixes(), considered) : List.of();
        List<DuplicateDetector.Match> dupes = ml1.map(r -> duplicates.match(recent, r.classification(), r.similar())).orElse(List.of());
        Map<String, Object> extra = new LinkedHashMap<>();
        extra.put("guidedFixes", fixes.stream().map(f -> Map.of("id", f.id(), "intent", f.intent())).toList());
        e = evaluator.store(requester, req.text(), selected, e, extra);
        boolean privileged = routed != null && routed.privileged();
        AnalyzeResponse.TeamRef team = routed == null ? routedTeam(d) : new AnalyzeResponse.TeamRef(routed.team(),
                taxonomy.team(routed.team()).label());
        return new AnalyzeResponse(e.analysisId(), d.type(), d.reason(), e.arm(), d.inPilot(), e.mlAvailable(),
                e.classification().map(this::prediction).orElse(null),
                team, question(d),
                routed == null ? List.of() : routed.fields(),
                privileged,
                privileged ? directory.managerOf(requester.getId()).map(m -> new AnalyzeResponse.PersonRef(m.getId(), m.getName())).orElse(null)
                        : null,
                fixes.stream().map(f -> new AnalyzeResponse.GuidedFix(f.id(), f.intent(), f.title(), f.steps(), f.selfService(), f.score()))
                        .toList(),
                dupes.stream().map(m -> new AnalyzeResponse.Duplicate(m.ticket().getId(), m.ticket().getRef(), m.ticket().getText(),
                        m.ticket().getStatus().db(), round(m.score()))).toList(),
                diag.map(x -> check(x, routed)).orElse(null),
                prefill(routed, diag));
    }

    /** Field values the diagnostics already know (taxonomy: field.prefillFrom), shown as editable defaults. */
    private static Map<String, String> prefill(Intent routed, Optional<DiagnosticsResult> diag) {
        if (routed == null || diag.isEmpty()) {
            return Map.of();
        }
        Map<String, String> out = new LinkedHashMap<>();
        for (FieldDef f : routed.fields()) {
            Object v = f.prefillFrom() == null ? null : diag.get().data().get(f.prefillFrom());
            if (v != null) {
                out.put(f.key(), v.toString());
            }
        }
        return out;
    }

    private AnalyzeResponse.Check check(DiagnosticsResult d, Intent routed) {
        AnalyzeResponse.Corrected corrected = d.correction()
                .map(c -> new AnalyzeResponse.Corrected(c.toIntent(), routed.label(), c.finding())).orElse(null);
        return new AnalyzeResponse.Check(d.source(), d.findings().stream().map(Finding::message).toList(),
                d.recommendations().stream().map(r -> new AnalyzeResponse.Advice(r.code(), r.label(), r.selfService())).toList(), corrected);
    }

    /** "That fixed it": records a SELF_RESOLVED ticket so self-service counts in the KPIs. */
    public TicketView selfResolved(Person requester, SelfResolvedRequest req) {
        Analysis analysis = evaluator.analysis(req.analysisId(), requester)
                .orElseThrow(() -> ApiException.notFound("Analysis " + req.analysisId()));
        if (Arm.fromDb(String.valueOf(analysis.getResult().get("arm"))) != Arm.TREATMENT) {
            throw ApiException.badRequest("Guided fixes are not part of this experience");
        }
        Map<String, Object> fix = RoutingEvaluator.storedGuidedFixes(analysis).stream()
                .filter(f -> Objects.equals(f.get("id"), req.articleId())).findFirst()
                .orElseThrow(() -> ApiException.badRequest("articleId was not offered in this analysis"));
        String intent = String.valueOf(fix.get("intent"));
        return tickets.createSelfResolved(requester, analysis.getText(), analysis.getSelectedCategory(), Arm.TREATMENT,
                RoutingEvaluator.storedClassification(analysis), intent, req.articleId(), analysis.getId());
    }

    /**
     * Intents the decision is about: the routed intent (AUTO), the question's options (ASK) or the suggestions (TRIAGE).
     * An AUTO decided by diagnostics keeps the original options for the audit trail, but those options were ruled out,
     * so their fixes are not offered.
     */
    private static Set<String> considered(Decision d) {
        if (d.type() == DecisionType.AUTO && d.intent() != null) {
            return Set.of(d.intent());
        }
        Set<String> s = new java.util.HashSet<>(d.options());
        if (d.intent() != null) {
            s.add(d.intent());
        }
        return s;
    }

    private List<KbArticle> guidedFixes(List<KbArticle> candidates, Set<String> considered) {
        return candidates.stream()
                .filter(a -> a.score() >= MIN_FIX_SCORE && considered.contains(a.intent()))
                .filter(a -> taxonomy.findIntent(a.intent()).map(i -> !i.privileged()).orElse(false))
                .limit(MAX_FIXES).toList();
    }

    private AnalyzeResponse.Prediction prediction(Classification c) {
        return new AnalyzeResponse.Prediction(c.intent(), label(c.intent()), c.confidence(), c.threshold(), c.evidenceTokens(),
                c.top().stream().filter(s -> taxonomy.hasIntent(s.intent()))
                        .map((ScoredIntent s) -> new AnalyzeResponse.Top(s.intent(), label(s.intent()), s.p())).toList(),
                c.explanation(), c.modelVersion());
    }

    private AnalyzeResponse.TeamRef routedTeam(Decision d) {
        if (d.team() == null || !(d.type() == DecisionType.AUTO || d.type() == DecisionType.RULE)) {
            return null;
        }
        return new AnalyzeResponse.TeamRef(d.team(), taxonomy.team(d.team()).label());
    }

    private AnalyzeResponse.Question question(Decision d) {
        if (d.type() != DecisionType.ASK) {
            return null;
        }
        return new AnalyzeResponse.Question(QUESTION_PROMPT, d.options().stream().map(taxonomy::intent)
                .map(i -> new AnalyzeResponse.Option(i.key(), i.question(), fields(i), i.privileged())).toList());
    }

    private static List<FieldDef> fields(Intent i) {
        return i.fields();
    }

    private String label(String intent) {
        return taxonomy.findIntent(intent).map(Intent::label).orElse(intent);
    }

    private static String blankToNull(String s) {
        return s == null || s.isBlank() ? null : s;
    }

    private static double round(double v) {
        return Math.round(v * 10000) / 10000.0;
    }
}
