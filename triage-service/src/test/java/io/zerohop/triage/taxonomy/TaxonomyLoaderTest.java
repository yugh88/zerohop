package io.zerohop.triage.taxonomy;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class TaxonomyLoaderTest {
    private final Taxonomy taxonomy = TaxonomyLoader.fromClasspath();

    @Test
    void hasElevenIntentsAndTwoPilotCategories() {
        assertThat(taxonomy.intents()).hasSize(11);
        assertThat(taxonomy.pilotCategories()).containsExactly("vpn_access", "laptop_performance");
    }

    @Test
    void everyIntentPointsAtAnExistingTeamAndCategory() {
        taxonomy.intents().forEach(i -> {
            assertThat(taxonomy.hasTeam(i.team())).as(i.key()).isTrue();
            assertThat(taxonomy.hasCategory(i.category())).as(i.key()).isTrue();
        });
        taxonomy.categories().forEach(c -> assertThat(taxonomy.hasTeam(c.legacyTeam())).as(c.key()).isTrue());
    }

    @Test
    void pilotIntentsBelongToPilotCategories() {
        taxonomy.intents().stream().filter(Intent::pilot)
                .forEach(i -> assertThat(taxonomy.isPilotCategory(i.category())).as(i.key()).isTrue());
    }

    @Test
    void legacyTeamFallsBackForUnknownCategory() {
        String fallback = taxonomy.routing().fallbackCategory();
        assertThat(taxonomy.legacyTeam(null)).isEqualTo(taxonomy.findCategory(fallback).orElseThrow().legacyTeam());
        assertThat(taxonomy.legacyTeam("no_such_category")).isEqualTo(taxonomy.legacyTeam(fallback));
    }

    @Test
    void pilotSiblingsAreSameCategoryPilotIntents() {
        Intent any = taxonomy.intents().stream().filter(Intent::pilot).findFirst().orElseThrow();
        assertThat(taxonomy.pilotSiblings(any.key())).isNotEmpty().doesNotContain(any.key())
                .allSatisfy(k -> assertThat(taxonomy.intent(k).category()).isEqualTo(any.category()));
        Intent nonPilot = taxonomy.intents().stream().filter(i -> !i.pilot()).findFirst().orElseThrow();
        assertThat(taxonomy.pilotSiblings(nonPilot.key())).isEmpty();
    }

    @Test
    void privilegedPilotIntentHasAnApprovalRule() {
        assertThat(taxonomy.intents().stream().filter(i -> i.pilot() && i.privileged()))
                .isNotEmpty().allSatisfy(i -> assertThat(i.needsApproval()).isTrue());
    }

    @Test
    void loadsFromAMountedFileTheSameAsFromTheClasspath(@org.junit.jupiter.api.io.TempDir java.nio.file.Path dir) throws Exception {
        java.nio.file.Path file = dir.resolve("taxonomy.json");
        try (var in = TaxonomyLoader.class.getResourceAsStream("/taxonomy.json")) {
            java.nio.file.Files.copy(in, file);
        }
        Taxonomy fromFile = new TaxonomyLoader().taxonomy(file.toString());
        assertThat(fromFile.intents()).hasSize(taxonomy.intents().size());
        assertThat(new TaxonomyLoader().taxonomy("").pilotCategories()).isEqualTo(taxonomy.pilotCategories());
    }

    @Test
    void rejectsIntentWithUnknownTeam() {
        String bad = """
                {"version":1,"pilotCategories":[],"routing":{"triageTeam":"t","securityTeam":"t","fallbackCategory":"c","provisioningFallbackTeam":"t"},
                 "teams":[{"key":"t","label":"T"}],"categories":[{"key":"c","label":"C","legacyTeam":"t"}],
                 "intents":[{"key":"i","label":"I","category":"c","team":"nope","privileged":false,"pilot":false,"question":"q"}],
                 "rerouteReasons":[]}""";
        assertThatThrownBy(() -> TaxonomyLoader.read(new ByteArrayInputStream(bad.getBytes(StandardCharsets.UTF_8))))
                .isInstanceOf(IllegalStateException.class).hasMessageContaining("unknown team");
    }
}
