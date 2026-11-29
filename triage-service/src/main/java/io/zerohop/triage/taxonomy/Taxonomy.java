package io.zerohop.triage.taxonomy;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

/** Immutable view of contracts/taxonomy.json: the single source of truth for categories, intents and teams. */
public final class Taxonomy {
    private final int version;
    private final List<String> pilotCategories;
    private final RoutingTeams routing;
    private final List<Team> teams;
    private final List<Category> categories;
    private final List<Intent> intents;
    private final List<RerouteReason> rerouteReasons;
    private final List<QuestionRule> questionRules;
    private final Map<String, Team> teamsByKey = new LinkedHashMap<>();
    private final Map<String, Category> categoriesByKey = new LinkedHashMap<>();
    private final Map<String, Intent> intentsByKey = new LinkedHashMap<>();

    public Taxonomy(int version, List<String> pilotCategories, RoutingTeams routing, List<Team> teams, List<Category> categories,
                    List<Intent> intents, List<RerouteReason> rerouteReasons) {
        this(version, pilotCategories, routing, teams, categories, intents, rerouteReasons, List.of());
    }

    public Taxonomy(int version, List<String> pilotCategories, RoutingTeams routing, List<Team> teams, List<Category> categories,
                    List<Intent> intents, List<RerouteReason> rerouteReasons, List<QuestionRule> questionRules) {
        this.version = version;
        this.pilotCategories = List.copyOf(pilotCategories);
        this.routing = routing;
        this.teams = List.copyOf(teams);
        this.categories = List.copyOf(categories);
        this.intents = List.copyOf(intents);
        this.rerouteReasons = List.copyOf(rerouteReasons);
        this.questionRules = questionRules == null ? List.of() : List.copyOf(questionRules);
        teams.forEach(t -> teamsByKey.put(t.key(), t));
        categories.forEach(c -> categoriesByKey.put(c.key(), c));
        intents.forEach(i -> intentsByKey.put(i.key(), i));
        validate();
    }

    private void validate() {
        if (routing == null) {
            throw new IllegalStateException("taxonomy.routing is missing");
        }
        for (Intent i : intents) {
            require(teamsByKey.containsKey(i.team()), "intent " + i.key() + " -> unknown team " + i.team());
            require(categoriesByKey.containsKey(i.category()), "intent " + i.key() + " -> unknown category " + i.category());
            require(i.expectedWorkH() != null && i.expectedWorkH() > 0, "intent " + i.key() + " needs a positive expectedWorkH");
            for (DiagnosticRule r : i.diagnosticRules()) {
                require(r.correctTo() == null || intentsByKey.containsKey(r.correctTo()),
                        "intent " + i.key() + " diagnostic rule -> unknown intent " + r.correctTo());
                require(i.diagnostics() != null, "intent " + i.key() + " has diagnostic rules but no diagnostics source");
            }
        }
        for (Category c : categories) {
            require(teamsByKey.containsKey(c.legacyTeam()), "category " + c.key() + " -> unknown team " + c.legacyTeam());
        }
        pilotCategories.forEach(c -> require(categoriesByKey.containsKey(c), "unknown pilot category " + c));
        for (QuestionRule r : questionRules) {
            java.util.stream.Stream.of(r.requires(), r.anyOf(), r.drop()).flatMap(List::stream)
                    .forEach(k -> require(intentsByKey.containsKey(k), "question rule -> unknown intent " + k));
            require(r.decide() == null || r.requires().contains(r.decide()) || r.anyOf().contains(r.decide()),
                    "question rule decides an intent it does not require: " + r.decide());
            require((r.decide() == null) != r.drop().isEmpty(), "question rule needs exactly one of decide / drop");
            require("identity".equals(r.source()) || "endpoint".equals(r.source()), "question rule source must be identity or endpoint");
        }
        require(teamsByKey.containsKey(routing.triageTeam()), "unknown triage team");
        require(teamsByKey.containsKey(routing.securityTeam()), "unknown security team");
        require(teamsByKey.containsKey(routing.provisioningFallbackTeam()), "unknown provisioning fallback team");
        require(categoriesByKey.containsKey(routing.fallbackCategory()), "unknown fallback category");
    }

    private static void require(boolean ok, String message) {
        if (!ok) {
            throw new IllegalStateException("Invalid taxonomy: " + message);
        }
    }

    public int version() { return version; }
    public List<String> pilotCategories() { return pilotCategories; }
    public RoutingTeams routing() { return routing; }
    public List<Team> teams() { return teams; }
    public List<Category> categories() { return categories; }
    public List<Intent> intents() { return intents; }
    public List<RerouteReason> rerouteReasons() { return rerouteReasons; }
    public List<QuestionRule> questionRules() { return questionRules; }

    public Optional<Intent> findIntent(String key) {
        return Optional.ofNullable(key == null ? null : intentsByKey.get(key));
    }

    public Intent intent(String key) {
        return findIntent(key).orElseThrow(() -> new IllegalArgumentException("Unknown intent: " + key));
    }

    public boolean hasIntent(String key) { return key != null && intentsByKey.containsKey(key); }
    public boolean hasTeam(String key) { return key != null && teamsByKey.containsKey(key); }
    public boolean hasCategory(String key) { return key != null && categoriesByKey.containsKey(key); }

    public Team team(String key) {
        Team t = teamsByKey.get(key);
        if (t == null) {
            throw new IllegalArgumentException("Unknown team: " + key);
        }
        return t;
    }

    public Optional<Category> findCategory(String key) {
        return Optional.ofNullable(key == null ? null : categoriesByKey.get(key));
    }

    /** Category key, or the fallback category when absent/unknown. */
    public String categoryOrFallback(String key) {
        return hasCategory(key) ? key : routing.fallbackCategory();
    }

    /** Today's routing: the selected category's default team. */
    public String legacyTeam(String categoryKey) {
        return categoriesByKey.get(categoryOrFallback(categoryKey)).legacyTeam();
    }

    public boolean isPilotCategory(String categoryKey) {
        return categoryKey != null && pilotCategories.contains(categoryKey);
    }

    /** Pilot intents in the same category as {@code intentKey}, in taxonomy order, excluding itself. */
    public List<String> pilotSiblings(String intentKey) {
        Intent top = intent(intentKey);
        if (!top.pilot()) {
            return List.of();
        }
        return intents.stream().filter(i -> i.pilot() && i.category().equals(top.category()) && !i.key().equals(intentKey))
                .map(Intent::key).toList();
    }

    public boolean isRerouteReason(String key) {
        return rerouteReasons.stream().anyMatch(r -> r.key().equals(key));
    }
}
