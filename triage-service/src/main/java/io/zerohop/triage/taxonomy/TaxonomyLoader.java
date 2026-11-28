package io.zerohop.triage.taxonomy;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** Reads classpath:taxonomy.json (copied from ../contracts by the build). */
@Configuration
public class TaxonomyLoader {

    static final String RESOURCE = "/taxonomy.json";

    record Raw(int version, List<String> pilotCategories, RoutingTeams routing, List<Team> teams, List<Category> categories,
               List<Intent> intents, List<RerouteReason> rerouteReasons) {
    }

    @Bean
    public Taxonomy taxonomy() {
        return fromClasspath();
    }

    public static Taxonomy fromClasspath() {
        try (InputStream in = TaxonomyLoader.class.getResourceAsStream(RESOURCE)) {
            if (in == null) {
                throw new IllegalStateException("taxonomy.json not on the classpath (expected from ../contracts)");
            }
            return read(in);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    public static Taxonomy read(InputStream in) throws IOException {
        ObjectMapper mapper = new ObjectMapper().configure(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, false);
        Raw raw = mapper.readValue(in, Raw.class);
        return new Taxonomy(raw.version(), raw.pilotCategories(), raw.routing(), raw.teams(), raw.categories(), raw.intents(),
                raw.rerouteReasons());
    }
}
