package io.zerohop.triage.people;

import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class MeController {
    public record Me(String id, String name, String email, String title, String site, List<String> roles, String team, String arm,
                     PersonRef manager) {
    }

    public record PersonRef(String id, String name) {
    }

    private final CurrentUser currentUser;
    private final Directory directory;
    private final ArmLookup arms;

    public MeController(CurrentUser currentUser, Directory directory, ArmLookup arms) {
        this.currentUser = currentUser;
        this.directory = directory;
        this.arms = arms;
    }

    @GetMapping("/api/me")
    public Me me() {
        Person p = currentUser.require();
        PersonRef manager = directory.managerOf(p.getId()).map(m -> new PersonRef(m.getId(), m.getName())).orElse(null);
        return new Me(p.getId(), p.getName(), p.getEmail(), p.getTitle(), p.getSite(), p.getRoles(), p.getTeam(), arms.armOf(p.getId()),
                manager);
    }
}
