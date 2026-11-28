package io.zerohop.triage.taxonomy;

import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class TaxonomyController {
    public record TaxonomyView(int version, List<String> pilotCategories, RoutingTeams routing, List<Team> teams, List<Category> categories,
                               List<Intent> intents, List<RerouteReason> rerouteReasons) {
    }

    private final Taxonomy taxonomy;

    public TaxonomyController(Taxonomy taxonomy) {
        this.taxonomy = taxonomy;
    }

    @GetMapping("/api/taxonomy")
    public TaxonomyView taxonomy() {
        return new TaxonomyView(taxonomy.version(), taxonomy.pilotCategories(), taxonomy.routing(), taxonomy.teams(), taxonomy.categories(), taxonomy.intents(),
                taxonomy.rerouteReasons());
    }
}
