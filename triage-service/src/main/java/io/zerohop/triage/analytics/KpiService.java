package io.zerohop.triage.analytics;

import io.zerohop.triage.admin.AuditedSettingsService;
import io.zerohop.triage.common.ApiException;
import io.zerohop.triage.common.Json;
import io.zerohop.triage.taxonomy.Category;
import io.zerohop.triage.taxonomy.Taxonomy;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.function.Predicate;
import java.util.stream.Collectors;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Pilot KPIs M1-M6 (doc 05) by period (baseline = before pilotStart; pilot = after, split by arm) for the pilot
 * population: tickets whose intent-based category or selected category is a pilot category (doc 03 section 3).
 * Everything is recomputed from tickets and ticket_events, so definitions can change over history.
 */
@Service
public class KpiService {
    public enum Period { BASELINE, CONTROL, TREATMENT }

    static final Set<String> OPEN = Set.of("triage", "queued", "in_progress", "awaiting_employee", "awaiting_approval", "fulfilling");
    static final Set<String> MODEL_ROUTED = Set.of("auto", "disambiguated");
    static final Duration REPEAT_WINDOW = Duration.ofDays(7);
    static final long BOOTSTRAP_SEED = 20261128L;
    /** Support-analyst actions that count as a first useful response (M5): not a reassignment, not the employee's own. */
    static final List<String> RESPONSE_EVENTS = List.of("claimed", "commented", "info_requested");
    static final String SELF_RESOLVED = "self_resolved";

    record Row(long id, String requesterId, String selectedCategory, String category, String intent, String team, String status,
               String arm, String routingDecision, int rerouteCount, int reopenCount, int duplicateCount, Integer csat, Instant createdAt,
               Instant resolvedAt, String pilotCategory) {
        boolean resolved() {
            return resolvedAt != null;
        }

        double hours() {
            return Duration.between(createdAt, resolvedAt).toMillis() / 3_600_000.0;
        }
    }

    public record GroupStats(int tickets, int resolved, Double meanHours, Double p50Hours, Double p90Hours, Double misrouteRate,
                             Double repeatRate, int openOver48h, Double openOver48hShare, Double reopenRate, Double zeroHandoffRate,
                             Double selfResolvedRate, Double csatMean, int csatN) {
    }

    public record Kpi(String key, String label, String unit, String better, Double treatment, Double control, Double baseline,
                      Double difference, Double ciLow, Double ciHigh, Double pValue, int nTreatment, int nControl, Double target,
                      String targetText, String status, Map<String, Object> secondary) {
    }

    public record Summary(String category, String categoryLabel, Instant pilotStart, Instant generatedAt, Instant dataUntil,
                          boolean simulated, Map<String, GroupStats> groups, List<Kpi> kpis) {
    }

    public record Point(int week, Double value, int n) {
    }

    public record Series(String key, List<Point> points) {
    }

    public record Timeseries(String metric, String category, String unit, Double target, List<Series> series) {
    }

    public record DecisionShare(String decision, long count, double share) {
    }

    public record Cell(String from, String to, long count) {
    }

    public record Matrix(List<String> rows, List<String> columns, Map<String, List<Cell>> byArm) {
    }

    public record Routing(String category, Matrix handoffs, Matrix selectedVsFinal) {
    }

    private final JdbcTemplate jdbc;
    private final Taxonomy taxonomy;
    private final AuditedSettingsService settings;
    private final KpiProperties props;
    private final Clock clock;

    public KpiService(JdbcTemplate jdbc, Taxonomy taxonomy, AuditedSettingsService settings, KpiProperties props, Clock clock) {
        this.jdbc = jdbc;
        this.taxonomy = taxonomy;
        this.settings = settings;
        this.props = props;
        this.clock = clock;
    }

    // ------------------------------------------------------------------ summary (KPI tiles)

    @org.springframework.cache.annotation.Cacheable(cacheNames = KpiCacheEvictor.CACHE, key = "{'summary', #category, #from, #to}")
    @Transactional(readOnly = true)
    public Summary summary(String category, Instant from, Instant to) {
        String cat = normaliseCategory(category);
        Instant pilotStart = pilotStart();
        List<Row> rows = load(cat, from, to);
        Instant now = clock.instant();
        Set<Long> repeats = repeats(rows);
        Map<Period, List<Row>> byPeriod = byPeriod(rows, pilotStart);
        Map<String, GroupStats> groups = new LinkedHashMap<>();
        for (Period p : Period.values()) {
            groups.put(p.name().toLowerCase(), stats(byPeriod.get(p), repeats, now));
        }
        List<Row> t = byPeriod.get(Period.TREATMENT);
        List<Row> c = byPeriod.get(Period.CONTROL);
        List<Row> b = byPeriod.get(Period.BASELINE);
        List<Kpi> kpis = List.of(m1(cat, t, c, b, pilotStart, from, to), m2(cat, t, c, b, pilotStart, from, to), m3(t, c, b, repeats),
                m4(t, c, b, now), m5(t, c, b, firstResponses()), m6(t, c, b));
        Instant until = rows.stream().map(Row::createdAt).max(Comparator.naturalOrder()).orElse(null);
        return new Summary(cat == null ? "both" : cat, categoryLabel(cat), pilotStart, now, until, true, groups, kpis);
    }

    private Kpi m1(String cat, List<Row> t, List<Row> c, List<Row> b, Instant pilotStart, Instant from, Instant to) {
        double[] th = hours(t);
        double[] ch = hours(c);
        double[] tp = hours(people(t));
        double[] cp = hours(people(c));
        double[] ci = Stats.bootstrapMeanDiffCi(th, ch, props.bootstrapResamples(), BOOTSTRAP_SEED);
        Stats.Effect logEffect = Stats.welch(logs(th), logs(ch));
        Double tm = nan(Stats.mean(th));
        Double cm = nan(Stats.mean(ch));
        Double target = cat == null ? null : props.resolutionHoursTarget().get(cat);
        Double peopleTarget = cat == null ? null : props.resolutionHoursPeopleTarget().get(cat);
        boolean met = cat != null
                ? m1Met(cat, tm, nan(Stats.mean(tp)))
                : eachCategory(pilotStart, from, to, (k, rows) -> m1Met(k, nan(Stats.mean(hours(rows))), nan(Stats.mean(hours(people(rows))))));
        String targetText = cat == null
                ? taxonomy.pilotCategories().stream().map(k -> shortLabel(k) + " ≤ " + fmt(props.resolutionHoursTarget().get(k)) + " h")
                .collect(Collectors.joining(", ")) + "; handled by people " + taxonomy.pilotCategories().stream()
                .map(k -> "≤ " + fmt(props.resolutionHoursPeopleTarget().get(k)) + " h").collect(Collectors.joining(" · "))
                : "≤ " + fmt(target) + " h; handled by people ≤ " + fmt(peopleTarget) + " h";
        Map<String, Object> secondary = new LinkedHashMap<>();
        secondary.put("p50Treatment", nan(Stats.percentile(th, 0.5)));
        secondary.put("p90Treatment", nan(Stats.percentile(th, 0.9)));
        secondary.put("p50Control", nan(Stats.percentile(ch, 0.5)));
        secondary.put("p90Control", nan(Stats.percentile(ch, 0.9)));
        secondary.put("reduction", tm == null || cm == null || cm == 0 ? null : 1 - tm / cm);
        secondary.put("logWelchZ", nan(logEffect.z()));
        secondary.put("peopleTreatment", nan(Stats.mean(tp)));
        secondary.put("peopleControl", nan(Stats.mean(cp)));
        secondary.put("peopleTarget", peopleTarget);
        secondary.put("peopleN", tp.length);
        return new Kpi("M1", "Mean resolution time", "hours", "lower", tm, cm, nan(Stats.mean(hours(b))),
                tm == null || cm == null ? null : tm - cm, nan(ci[0]), nan(ci[1]), nan(logEffect.pValue()), th.length, ch.length,
                target, targetText, met ? "on_target" : "not_yet", secondary);
    }

    /** Committed M1 (doc 05): the treatment mean meets both lines, all tickets and tickets handled by people. */
    private boolean m1Met(String cat, Double allHours, Double peopleHours) {
        Double target = props.resolutionHoursTarget().get(cat);
        Double peopleTarget = props.resolutionHoursPeopleTarget().get(cat);
        return target != null && peopleTarget != null && allHours != null && peopleHours != null && allHours <= target
                && peopleHours <= peopleTarget;
    }

    /** "Both": every pilot category must meet its own target, judged on its own treatment tickets. */
    private boolean eachCategory(Instant pilotStart, Instant from, Instant to, java.util.function.BiPredicate<String, List<Row>> met) {
        for (String k : taxonomy.pilotCategories()) {
            if (!met.test(k, byPeriod(load(k, from, to), pilotStart).get(Period.TREATMENT))) {
                return false;
            }
        }
        return true;
    }

    private Kpi m2(String cat, List<Row> t, List<Row> c, List<Row> b, Instant pilotStart, Instant from, Instant to) {
        Predicate<Row> misrouted = r -> r.rerouteCount() > 0;
        Double target = cat == null ? null : props.misrouteTarget().get(cat);
        boolean met = cat != null
                ? atMost(rate(t, misrouted), target)
                : eachCategory(pilotStart, from, to, (k, rows) -> atMost(rate(rows, misrouted), props.misrouteTarget().get(k)));
        String targetText = cat == null
                ? taxonomy.pilotCategories().stream().map(k -> shortLabel(k) + " ≤ " + pct(props.misrouteTarget().get(k)))
                .collect(Collectors.joining(", "))
                : "≤ " + pct(target);
        Stats.Effect e = Stats.twoProportion(count(t, misrouted), t.size(), count(c, misrouted), c.size());
        return new Kpi("M2", "Incorrect-routing rate", "rate", "lower", rate(t, misrouted), rate(c, misrouted), rate(b, misrouted),
                nan(e.difference()), nan(e.ciLow()), nan(e.ciHigh()), nan(e.pValue()), t.size(), c.size(), target, targetText,
                met ? "on_target" : "not_yet", Map.of());
    }

    private static boolean atMost(Double value, Double target) {
        return value != null && target != null && value <= target;
    }

    private Kpi m3(List<Row> t, List<Row> c, List<Row> b, Set<Long> repeats) {
        return rateKpi("M3", "Repeat-contact rate", "lower", t, c, b, r -> repeats.contains(r.id()), props.repeatTarget(),
                "≤ " + pct(props.repeatTarget()), true, Map.of());
    }

    private Kpi m4(List<Row> t, List<Row> c, List<Row> b, Instant now) {
        Predicate<Row> openOld = r -> OPEN.contains(r.status()) && r.createdAt().isBefore(now.minus(Duration.ofHours(props.openAgeHours())));
        Predicate<Row> guard = r -> openOld.test(r) || r.reopenCount() > 0;
        Stats.Effect e = Stats.twoProportion(count(t, guard), t.size(), count(c, guard), c.size());
        boolean nonInferior = !Double.isNaN(e.ciHigh()) && e.ciHigh() < props.unresolvedMargin();
        Map<String, Object> secondary = new LinkedHashMap<>();
        secondary.put("openOver48hTreatment", count(t, openOld));
        secondary.put("openOver48hControl", count(c, openOld));
        secondary.put("reopenRateTreatment", rate(t, r -> r.reopenCount() > 0));
        secondary.put("reopenRateControl", rate(c, r -> r.reopenCount() > 0));
        secondary.put("guardrailRateTreatment", rate(t, guard));
        secondary.put("guardrailRateControl", rate(c, guard));
        // The value shown is the rate the guardrail is judged on (doc 05): open over 48 h or reopened.
        return new Kpi("M4", "Unresolved guardrail", "rate", "lower", rate(t, guard), rate(c, guard), rate(b, guard),
                nan(e.difference()), nan(e.ciLow()), nan(e.ciHigh()), nan(e.pValue()), t.size(), c.size(), props.unresolvedMargin(),
                "Not worse than control (margin +" + pts(props.unresolvedMargin()) + " pts on open > " + props.openAgeHours()
                        + " h or reopened)", nonInferior ? "on_target" : "not_yet", secondary);
    }

    /**
     * M5 (doc 05): share of resolved requests the employee fixed with a guided fix (self-fix), and the first useful response:
     * time to the first support-analyst action that is not a reassignment, or to the self-fix. The response part is reported
     * only when both arms have analyst actions recorded; until then it reads "measured from week 1" and M5 is not met.
     */
    private Kpi m5(List<Row> t, List<Row> c, List<Row> b, Map<Long, Instant> firstResponse) {
        List<Row> tr = t.stream().filter(Row::resolved).toList();
        List<Row> cr = c.stream().filter(Row::resolved).toList();
        List<Row> br = b.stream().filter(Row::resolved).toList();
        Predicate<Row> selfFix = r -> SELF_RESOLVED.equals(r.status());
        Stats.Effect e = Stats.twoProportion(count(tr, selfFix), tr.size(), count(cr, selfFix), cr.size());
        Double share = rate(tr, selfFix);
        double[] tf = firstResponseHours(t, firstResponse);
        double[] cf = firstResponseHours(c, firstResponse);
        boolean measured = tf != null && cf != null;
        Double tfm = measured ? nan(Stats.mean(tf)) : null;
        Double cfm = measured ? nan(Stats.mean(cf)) : null;
        Double reduction = tfm == null || cfm == null || cfm == 0 ? null : 1 - tfm / cfm;
        boolean met = share != null && share >= props.selfResolvedTarget() && reduction != null
                && reduction >= props.firstResponseReductionTarget();
        Map<String, Object> secondary = new LinkedHashMap<>();
        secondary.put("firstResponseMeasured", measured);
        secondary.put("firstResponseTreatment", tfm);
        secondary.put("firstResponseControl", cfm);
        secondary.put("firstResponseReduction", reduction);
        secondary.put("firstResponseTarget", props.firstResponseReductionTarget());
        secondary.put("firstResponseN", measured ? tf.length + cf.length : 0);
        String targetText = "first useful response −" + pct(props.firstResponseReductionTarget()) + " vs control"
                + (measured ? "" : " (measured from week 1)") + "; self-fix ≥ " + pct(props.selfResolvedTarget());
        return new Kpi("M5", "First useful response · self-fix", "rate", "higher", share, rate(cr, selfFix), rate(br, selfFix),
                nan(e.difference()), nan(e.ciLow()), nan(e.ciHigh()), nan(e.pValue()), tr.size(), cr.size(), props.selfResolvedTarget(),
                targetText, met ? "on_target" : "not_yet", secondary);
    }

    /**
     * Hours to the first useful response for each ticket that has one: a support-analyst action, or the self-fix itself.
     * Null when no ticket in the group has a support-analyst action yet (the simulated history records none).
     */
    static double[] firstResponseHours(List<Row> rows, Map<Long, Instant> firstResponse) {
        if (rows.stream().noneMatch(r -> firstResponse.containsKey(r.id()))) {
            return null;
        }
        return rows.stream().map(r -> {
            Instant at = firstResponse.get(r.id());
            if (SELF_RESOLVED.equals(r.status()) && r.resolved() && (at == null || r.resolvedAt().isBefore(at))) {
                at = r.resolvedAt();
            }
            return at == null ? null : Duration.between(r.createdAt(), at).toMillis() / 3_600_000.0;
        }).filter(Objects::nonNull).mapToDouble(Double::doubleValue).toArray();
    }

    /** First support-analyst action per ticket: one of {@link #RESPONSE_EVENTS}, not by the system or the requester. */
    Map<Long, Instant> firstResponses() {
        String in = RESPONSE_EVENTS.stream().map(x -> "?").collect(Collectors.joining(","));
        Map<Long, Instant> out = new HashMap<>();
        jdbc.query("select e.ticket_id, min(e.at) as first_at from ticket_events e join tickets t on t.id = e.ticket_id where e.type in ("
                        + in + ") and e.actor_id <> 'system' and e.actor_id <> t.requester_id group by e.ticket_id",
                (org.springframework.jdbc.core.RowCallbackHandler) rs -> out.put(rs.getLong(1),
                        rs.getObject(2, OffsetDateTime.class).toInstant()), RESPONSE_EVENTS.toArray());
        return out;
    }

    static List<Row> people(List<Row> rows) {
        return rows.stream().filter(r -> !SELF_RESOLVED.equals(r.status())).toList();
    }

    private Kpi m6(List<Row> t, List<Row> c, List<Row> b) {
        double[] tc = csat(t);
        double[] cc = csat(c);
        Stats.Effect e = Stats.welch(tc, cc);
        boolean met = !Double.isNaN(e.difference()) && e.difference() >= props.csatDeltaTarget();
        return new Kpi("M6", "Employee satisfaction (CSAT)", "score", "higher", nan(Stats.mean(tc)), nan(Stats.mean(cc)),
                nan(Stats.mean(csat(b))), nan(e.difference()), nan(e.ciLow()), nan(e.ciHigh()), nan(e.pValue()), tc.length, cc.length,
                props.csatDeltaTarget(), "+" + fmt(props.csatDeltaTarget()) + " vs control", met ? "on_target" : "not_yet", Map.of());
    }

    private static Kpi rateKpi(String key, String label, String better, List<Row> t, List<Row> c, List<Row> b, Predicate<Row> hit,
                               double target, String targetText, boolean lowerIsBetter, Map<String, Object> secondary) {
        Stats.Effect e = Stats.twoProportion(count(t, hit), t.size(), count(c, hit), c.size());
        Double tv = rate(t, hit);
        boolean met = tv != null && (lowerIsBetter ? tv <= target : tv >= target);
        return new Kpi(key, label, "rate", better, tv, rate(c, hit), rate(b, hit), nan(e.difference()), nan(e.ciLow()), nan(e.ciHigh()),
                nan(e.pValue()), t.size(), c.size(), target, targetText, met ? "on_target" : "not_yet", secondary);
    }

    // ------------------------------------------------------------------ timeseries

    @org.springframework.cache.annotation.Cacheable(cacheNames = KpiCacheEvictor.CACHE, key = "{'series', #metric, #category}")
    @Transactional(readOnly = true)
    public Timeseries timeseries(String metric, String category) {
        String cat = normaliseCategory(category);
        Instant pilotStart = pilotStart();
        List<Row> rows = load(cat, null, null);
        Set<Long> repeats = repeats(rows);
        String unit;
        Double target;
        java.util.function.Function<List<Row>, Point> agg;
        switch (metric == null ? "resolution_hours" : metric) {
            case "resolution_hours" -> {
                unit = "hours";
                target = cat == null ? null : props.resolutionHoursTarget().get(cat);
                agg = rs -> new Point(0, nan(Stats.mean(hours(rs))), (int) rs.stream().filter(Row::resolved).count());
            }
            case "misroute_rate" -> {
                unit = "rate";
                target = cat == null ? null : props.misrouteTarget().get(cat);
                agg = rs -> new Point(0, rate(rs, r -> r.rerouteCount() > 0), rs.size());
            }
            case "repeat_rate" -> {
                unit = "rate";
                target = props.repeatTarget();
                agg = rs -> new Point(0, rate(rs, r -> repeats.contains(r.id())), rs.size());
            }
            default -> throw ApiException.badRequest("metric must be resolution_hours, misroute_rate or repeat_rate");
        }
        Map<String, TreeMap<Integer, List<Row>>> byKeyWeek = new LinkedHashMap<>();
        for (String k : List.of("baseline", "control", "treatment")) {
            byKeyWeek.put(k, new TreeMap<>());
        }
        Instant now = clock.instant();
        for (Row r : rows) {
            int week = (int) Math.floorDiv(Duration.between(pilotStart, r.createdAt()).toHours(), 24 * 7);
            if (week >= 0 && pilotStart.plus(Duration.ofDays(7L * (week + 1))).isAfter(now)) {
                continue; // only complete weeks: a partial week is a misleading point at the end of the line
            }
            String key = r.createdAt().isBefore(pilotStart) ? "baseline" : r.arm();
            int label = week < 0 ? week : week + 1; // baseline weeks -6..-1, pilot weeks 1..6
            byKeyWeek.get(key).computeIfAbsent(label, w -> new ArrayList<>()).add(r);
        }
        List<Series> series = new ArrayList<>();
        byKeyWeek.forEach((k, weeks) -> series.add(new Series(k, weeks.entrySet().stream().map(e -> {
            Point p = agg.apply(e.getValue());
            return new Point(e.getKey(), p.value(), p.n());
        }).toList())));
        return new Timeseries(metric == null ? "resolution_hours" : metric, cat == null ? "both" : cat, unit, target, series);
    }

    // ------------------------------------------------------------------ model / routing health (treatment, pilot period)

    @org.springframework.cache.annotation.Cacheable(cacheNames = KpiCacheEvictor.CACHE, key = "{'health', #category}")
    @Transactional(readOnly = true)
    public Map<String, Object> routingHealth(String category) {
        String cat = normaliseCategory(category);
        Instant pilotStart = pilotStart();
        List<Row> treated = byPeriod(load(cat, null, null), pilotStart).get(Period.TREATMENT);
        Map<String, Long> counts = new LinkedHashMap<>();
        for (String d : List.of("auto", "disambiguated", "triage", "rule", "self_service", "legacy")) {
            counts.put(d, 0L);
        }
        treated.forEach(r -> counts.merge(r.routingDecision(), 1L, Long::sum));
        long total = treated.size();
        List<DecisionShare> mix = counts.entrySet().stream()
                .map(e -> new DecisionShare(e.getKey(), e.getValue(), total == 0 ? 0 : (double) e.getValue() / total)).toList();
        List<Row> modelRoutedResolved = treated.stream().filter(r -> MODEL_ROUTED.contains(r.routingDecision()) && r.resolved()).toList();
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("category", cat == null ? "both" : cat);
        out.put("tickets", total);
        out.put("decisionMix", mix);
        out.put("coverage", total == 0 ? null : (double) counts.get("auto") / total);
        out.put("askRate", total == 0 ? null : (double) counts.get("disambiguated") / total);
        out.put("triageRate", total == 0 ? null : (double) counts.get("triage") / total);
        out.put("precisionProxy", rate(modelRoutedResolved, r -> r.rerouteCount() == 0));
        out.put("precisionProxyN", modelRoutedResolved.size());
        return out;
    }

    @org.springframework.cache.annotation.Cacheable(cacheNames = KpiCacheEvictor.CACHE, key = "{'routing', #category}")
    @Transactional(readOnly = true)
    public Routing routing(String category) {
        String cat = normaliseCategory(category);
        Instant pilotStart = pilotStart();
        List<Row> pilot = load(cat, null, null).stream().filter(r -> !r.createdAt().isBefore(pilotStart)).toList();
        Map<Long, String> armOf = pilot.stream().collect(Collectors.toMap(Row::id, Row::arm));
        Map<String, Map<String, Long>> handoffs = new HashMap<>();
        record Rerouted(long ticketId, String data) {
        }
        for (Rerouted e : jdbc.query("select ticket_id, data from ticket_events where type = 'rerouted'",
                (rs, i) -> new Rerouted(rs.getLong(1), Objects.toString(rs.getString(2), "{}")))) {
            String arm = armOf.get(e.ticketId());
            if (arm == null) {
                continue;
            }
            Map<String, Object> d = Json.readMap(e.data());
            String key = d.get("fromTeam") + "\u0000" + d.get("toTeam");
            handoffs.computeIfAbsent(arm, a -> new HashMap<>()).merge(key, 1L, Long::sum);
        }
        List<String> teams = taxonomy.teams().stream().map(io.zerohop.triage.taxonomy.Team::key).toList();
        Map<String, List<Cell>> handoffCells = new LinkedHashMap<>();
        Map<String, List<Cell>> selectedCells = new LinkedHashMap<>();
        for (String arm : List.of("control", "treatment")) {
            handoffCells.put(arm, cells(handoffs.getOrDefault(arm, Map.of())));
            Map<String, Long> sel = new HashMap<>();
            pilot.stream().filter(r -> r.arm().equals(arm)).forEach(r -> sel.merge(r.selectedCategory() + "\u0000" + r.team(), 1L, Long::sum));
            selectedCells.put(arm, cells(sel));
        }
        List<String> categories = taxonomy.categories().stream().map(Category::key).toList();
        return new Routing(cat == null ? "both" : cat, new Matrix(teams, teams, handoffCells), new Matrix(categories, teams, selectedCells));
    }

    private static List<Cell> cells(Map<String, Long> m) {
        return m.entrySet().stream().map(e -> {
            String[] k = e.getKey().split("\u0000", 2);
            return new Cell(k[0], k[1], e.getValue());
        }).sorted(Comparator.comparing(Cell::from).thenComparing(Cell::to)).toList();
    }

    // ------------------------------------------------------------------ data

    List<Row> load(String category, Instant from, Instant to) {
        List<String> pilotCats = taxonomy.pilotCategories();
        String in = pilotCats.stream().map(x -> "?").collect(Collectors.joining(","));
        List<Object> args = new ArrayList<>(pilotCats);
        args.addAll(pilotCats);
        List<Row> rows = jdbc.query("select id, requester_id, selected_category, category, intent, team, status, arm, routing_decision, reroute_count, "
                        + "reopen_count, duplicate_count, csat, created_at, resolved_at from tickets where showcase = false and (category in ("
                        + in + ") or selected_category in (" + in + "))",
                (rs, i) -> {
                    String cat = rs.getString("category");
                    String sel = rs.getString("selected_category");
                    String pilotCat = taxonomy.isPilotCategory(cat) ? cat : sel;
                    OffsetDateTime resolved = rs.getObject("resolved_at", OffsetDateTime.class);
                    int csat = rs.getInt("csat");
                    Integer csatOrNull = rs.wasNull() ? null : csat;
                    return new Row(rs.getLong("id"), rs.getString("requester_id"), sel, cat, rs.getString("intent"), rs.getString("team"),
                            rs.getString("status"),
                            rs.getString("arm"), rs.getString("routing_decision"), rs.getInt("reroute_count"), rs.getInt("reopen_count"),
                            rs.getInt("duplicate_count"), csatOrNull, rs.getObject("created_at", OffsetDateTime.class).toInstant(),
                            resolved == null ? null : resolved.toInstant(), pilotCat);
                }, args.toArray());
        return rows.stream().filter(r -> category == null || category.equals(r.pilotCategory()))
                .filter(r -> from == null || !r.createdAt().isBefore(from))
                .filter(r -> to == null || r.createdAt().isBefore(to)).toList();
    }

    /** M3 numerator: reopened, merged follow-up, or a new ticket by the same employee with the same intent within 7 days. */
    static Set<Long> repeats(List<Row> rows) {
        Set<Long> out = new HashSet<>();
        Map<String, Instant> lastByKey = new HashMap<>();
        rows.stream().sorted(Comparator.comparing(Row::createdAt)).forEach(r -> {
            if (r.reopenCount() > 0 || r.duplicateCount() > 0) {
                out.add(r.id());
            }
            if (r.intent() != null) {
                String key = r.requesterId() + "|" + r.intent();
                Instant prev = lastByKey.put(key, r.createdAt());
                if (prev != null && !r.createdAt().isAfter(prev.plus(REPEAT_WINDOW))) {
                    out.add(r.id());
                }
            }
        });
        return out;
    }

    static Map<Period, List<Row>> byPeriod(List<Row> rows, Instant pilotStart) {
        Map<Period, List<Row>> m = new EnumMap<>(Period.class);
        for (Period p : Period.values()) {
            m.put(p, new ArrayList<>());
        }
        for (Row r : rows) {
            if (pilotStart != null && r.createdAt().isBefore(pilotStart)) {
                m.get(Period.BASELINE).add(r);
            } else {
                m.get("treatment".equals(r.arm()) ? Period.TREATMENT : Period.CONTROL).add(r);
            }
        }
        return m;
    }

    GroupStats stats(List<Row> rows, Set<Long> repeats, Instant now) {
        double[] h = hours(rows);
        List<Row> resolved = rows.stream().filter(Row::resolved).toList();
        Predicate<Row> openOld = r -> OPEN.contains(r.status()) && r.createdAt().isBefore(now.minus(Duration.ofHours(props.openAgeHours())));
        double[] cs = csat(rows);
        return new GroupStats(rows.size(), resolved.size(), nan(Stats.mean(h)), nan(Stats.percentile(h, 0.5)), nan(Stats.percentile(h, 0.9)),
                rate(rows, r -> r.rerouteCount() > 0), rate(rows, r -> repeats.contains(r.id())), (int) count(rows, openOld),
                rate(rows, openOld), rate(rows, r -> r.reopenCount() > 0), rate(resolved, r -> r.rerouteCount() == 0),
                rate(resolved, r -> "self_resolved".equals(r.status())), nan(Stats.mean(cs)), cs.length);
    }

    private Instant pilotStart() {
        Instant s = settings.current().pilotStart();
        return s == null ? clock.instant().minus(Duration.ofDays(42)) : s;
    }

    private String normaliseCategory(String category) {
        if (category == null || category.isBlank() || category.equals("both")) {
            return null;
        }
        if (!taxonomy.isPilotCategory(category)) {
            throw ApiException.badRequest("category must be both or one of " + taxonomy.pilotCategories());
        }
        return category;
    }

    private String categoryLabel(String cat) {
        if (cat == null) {
            return taxonomy.pilotCategories().stream().map(this::shortLabel).collect(Collectors.joining(" & "));
        }
        return shortLabel(cat);
    }

    private String shortLabel(String key) {
        return taxonomy.findCategory(key).map(Category::label).orElse(key);
    }

    static double[] hours(List<Row> rows) {
        return rows.stream().filter(Row::resolved).mapToDouble(Row::hours).toArray();
    }

    static double[] logs(double[] hours) {
        double[] out = new double[hours.length];
        for (int i = 0; i < hours.length; i++) {
            out[i] = Math.log(Math.max(hours[i], 0.01));
        }
        return out;
    }

    static double[] csat(List<Row> rows) {
        return rows.stream().map(Row::csat).filter(Objects::nonNull).mapToDouble(Integer::doubleValue).toArray();
    }

    static long count(List<Row> rows, Predicate<Row> p) {
        return rows.stream().filter(p).count();
    }

    static Double rate(List<Row> rows, Predicate<Row> p) {
        return rows.isEmpty() ? null : (double) count(rows, p) / rows.size();
    }

    static Double nan(double v) {
        return Double.isNaN(v) || Double.isInfinite(v) ? null : v;
    }

    private static String fmt(Double v) {
        return v == null ? "?" : (v == Math.floor(v) ? String.valueOf(v.intValue()) : String.valueOf(v));
    }

    private static String pct(Double v) {
        return v == null ? "?" : Math.round(v * 100) + "%";
    }

    private static String pts(double v) {
        return String.valueOf(Math.round(v * 100));
    }
}
