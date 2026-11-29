package io.zerohop.triage.intake;

import io.zerohop.triage.ml.MlClient;
import io.zerohop.triage.ml.dto.Candidate;
import io.zerohop.triage.ml.dto.Classification;
import io.zerohop.triage.ml.dto.Similarity;
import io.zerohop.triage.taxonomy.Intent;
import io.zerohop.triage.taxonomy.Taxonomy;
import io.zerohop.triage.workflow.Ticket;
import io.zerohop.triage.workflow.TicketRepository;
import io.zerohop.triage.workflow.TicketStatus;
import java.time.Clock;
import java.time.Duration;
import java.util.Comparator;
import java.util.EnumSet;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Repeat-contact detection (doc 04: same category, last 7 days, employee confirms). A candidate is one of the requester's
 * open or resolved tickets from the last 7 days in the same category as the new text's predicted intent, and either the
 * same intent (the M3 definition of a repeat) or text similarity >= 0.55. Text similarity alone almost never fires on
 * short ticket texts (3% of same-issue pairs reach 0.55, see docs/DECISIONS-LOG.md), so the intent is the main signal.
 */
@Component
public class DuplicateDetector {
    static final Set<TicketStatus> CANDIDATE_STATUSES = EnumSet.of(TicketStatus.TRIAGE, TicketStatus.QUEUED, TicketStatus.IN_PROGRESS,
            TicketStatus.AWAITING_EMPLOYEE, TicketStatus.AWAITING_APPROVAL, TicketStatus.FULFILLING, TicketStatus.RESOLVED);
    static final int MAX_SHOWN = 3;

    public record Match(Ticket ticket, double score, boolean sameIntent) {
    }

    private final TicketRepository tickets;
    private final MlClient ml;
    private final Taxonomy taxonomy;
    private final Clock clock;
    private final Duration window;
    private final double threshold;

    public DuplicateDetector(TicketRepository tickets, MlClient ml, Taxonomy taxonomy, Clock clock, @Value("${zerohop.workflow.duplicate-window}") Duration window,
                             @Value("${zerohop.workflow.duplicate-threshold}") double threshold) {
        this.tickets = tickets;
        this.ml = ml;
        this.taxonomy = taxonomy;
        this.clock = clock;
        this.window = window;
        this.threshold = threshold;
    }

    /** The requester's open or resolved tickets from the last 7 days (looked up before the ML call, sent as candidates). */
    @Transactional(readOnly = true)
    public List<Ticket> candidates(String requesterId) {
        return tickets.findTop20ByRequesterIdAndCreatedAtAfterAndStatusInOrderByCreatedAtDesc(requesterId, clock.instant().minus(window),
                CANDIDATE_STATUSES);
    }

    /** Same category as the predicted intent, and same intent or similarity >= threshold; same intent first. */
    public List<Match> match(List<Ticket> recent, Classification c, List<Similarity> similarity) {
        String intent = c.intent();
        String category = taxonomy.findIntent(intent).map(Intent::category).orElse(null);
        Map<String, Double> scores = new HashMap<>();
        similarity.forEach(s -> scores.put(s.id(), s.score()));
        return recent.stream().filter(t -> category != null && category.equals(t.getCategory()))
                .map(t -> new Match(t, scores.getOrDefault(String.valueOf(t.getId()), 0.0), intent.equals(t.getIntent())))
                .filter(m -> m.sameIntent() || m.score() >= threshold)
                .sorted(Comparator.comparing(Match::sameIntent).reversed().thenComparing(Comparator.comparingDouble(Match::score).reversed()))
                .limit(MAX_SHOWN).toList();
    }

    /** Convenience for callers without a combined analyze call: lookup, similarity request, match. */
    public List<Match> find(String requesterId, String text, Classification c) {
        List<Ticket> recent = candidates(requesterId);
        if (recent.isEmpty()) {
            return List.of();
        }
        return match(recent, c, ml.similar(text, toCandidates(recent)));
    }

    public static List<Candidate> toCandidates(List<Ticket> recent) {
        return recent.stream().map(t -> new Candidate(String.valueOf(t.getId()), t.getText())).toList();
    }
}
