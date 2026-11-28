package io.zerohop.triage.intake;

import io.zerohop.triage.ml.MlClient;
import io.zerohop.triage.ml.dto.Candidate;
import io.zerohop.triage.ml.dto.Similarity;
import io.zerohop.triage.workflow.Ticket;
import io.zerohop.triage.workflow.TicketRepository;
import io.zerohop.triage.workflow.TicketStatus;
import java.time.Clock;
import java.time.Duration;
import java.util.EnumSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/** Repeat-contact detection: the requester's open or resolved tickets from the last 7 days, similarity >= 0.55. */
@Component
public class DuplicateDetector {
    static final Set<TicketStatus> CANDIDATE_STATUSES = EnumSet.of(TicketStatus.TRIAGE, TicketStatus.QUEUED, TicketStatus.IN_PROGRESS,
            TicketStatus.AWAITING_EMPLOYEE, TicketStatus.AWAITING_APPROVAL, TicketStatus.FULFILLING, TicketStatus.RESOLVED);
    static final int MAX_SHOWN = 3;

    public record Match(Ticket ticket, double score) {
    }

    private final TicketRepository tickets;
    private final MlClient ml;
    private final Clock clock;
    private final Duration window;
    private final double threshold;

    public DuplicateDetector(TicketRepository tickets, MlClient ml, Clock clock, @Value("${zerohop.workflow.duplicate-window}") Duration window,
                             @Value("${zerohop.workflow.duplicate-threshold}") double threshold) {
        this.tickets = tickets;
        this.ml = ml;
        this.clock = clock;
        this.window = window;
        this.threshold = threshold;
    }

    @Transactional(readOnly = true)
    public List<Match> find(String requesterId, String text) {
        List<Ticket> recent = tickets.findTop20ByRequesterIdAndCreatedAtAfterAndStatusInOrderByCreatedAtDesc(requesterId,
                clock.instant().minus(window), CANDIDATE_STATUSES);
        if (recent.isEmpty()) {
            return List.of();
        }
        Map<String, Ticket> byId = recent.stream().collect(Collectors.toMap(t -> String.valueOf(t.getId()), Function.identity()));
        List<Similarity> scores = ml.similar(text, recent.stream().map(t -> new Candidate(String.valueOf(t.getId()), t.getText())).toList());
        return scores.stream().filter(s -> s.score() >= threshold && byId.containsKey(s.id()))
                .sorted((a, b) -> Double.compare(b.score(), a.score())).limit(MAX_SHOWN)
                .map(s -> new Match(byId.get(s.id()), s.score())).toList();
    }
}
