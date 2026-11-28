package io.zerohop.triage.people;

import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

/** demo profile only: the personas offered by the UI's persona switcher. Public (no header yet). */
@RestController
@Profile("demo")
public class DemoPersonaController {
    public record Persona(String id, String name, String title, List<String> roles, String team, String arm) {
    }

    private final Directory directory;
    private final ArmLookup arms;
    private final List<String> personaIds;

    public DemoPersonaController(Directory directory, ArmLookup arms, @Value("${zerohop.demo.personas:}") List<String> personaIds) {
        this.directory = directory;
        this.arms = arms;
        this.personaIds = personaIds;
    }

    @GetMapping("/api/demo/personas")
    public List<Persona> personas() {
        return personaIds.stream().map(directory::find).flatMap(java.util.Optional::stream)
                .map(p -> new Persona(p.getId(), p.getName(), p.getTitle(), p.getRoles(), p.getTeam(),
                        p.hasRole(Person.EMPLOYEE) ? arms.armOf(p.getId()) : null))
                .toList();
    }
}
