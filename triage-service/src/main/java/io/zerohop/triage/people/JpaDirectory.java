package io.zerohop.triage.people;

import java.util.List;
import java.util.Optional;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/** Directory backed by the local people table (seeded in the demo; synced from the IdP in production). */
@Component
@Transactional(readOnly = true)
public class JpaDirectory implements Directory {
    private final PersonRepository people;

    public JpaDirectory(PersonRepository people) {
        this.people = people;
    }

    @Override
    public Optional<Person> find(String id) {
        return id == null ? Optional.empty() : people.findById(id);
    }

    @Override
    public List<Person> findAll(java.util.Collection<String> ids) {
        return ids.isEmpty() ? List.of() : people.findAllById(ids);
    }

    @Override
    public Optional<Person> managerOf(String personId) {
        return find(personId).map(Person::getManagerId).flatMap(this::find);
    }

    @Override
    public List<Person> agentsOf(String team) {
        return people.findByTeamOrderByIdAsc(team).stream().filter(p -> p.hasRole(Person.AGENT)).toList();
    }
}
