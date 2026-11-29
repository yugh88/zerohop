package io.zerohop.triage.taxonomy;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Reads classpath:taxonomy.json (copied from ../contracts by the build), or the file named by
 * {@code zerohop.taxonomy-path} (Kubernetes mounts the shared ConfigMap there, the same file ml-service reads).
 */
@Configuration
public class TaxonomyLoader {

    static final String RESOURCE = "/taxonomy.json";

    record Raw(int version, List<String> pilotCategories, RoutingTeams routing, List<Team> teams, List<Category> categories,
               List<Intent> intents, List<RerouteReason> rerouteReasons, List<QuestionRule> questionRules) {
    }

    @Bean
    public Taxonomy taxonomy(@Value("${zerohop.taxonomy-path:}") String path) {
        return path == null || path.isBlank() ? fromClasspath() : fromFile(Path.of(path));
    }

    public static Taxonomy fromFile(Path path) {
        try (InputStream in = Files.newInputStream(path)) {
            return read(in);
        } catch (IOException e) {
            throw new UncheckedIOException("Cannot read taxonomy from " + path, e);
        }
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
                raw.rerouteReasons(), raw.questionRules());
    }
}
