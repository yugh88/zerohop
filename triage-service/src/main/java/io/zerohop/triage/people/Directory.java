package io.zerohop.triage.people;

import java.util.List;
import java.util.Optional;

/** Port to the corporate directory (people, managers, team membership). */
public interface Directory {
    Optional<Person> find(String id);

    Optional<Person> managerOf(String personId);

    /** The named backup approver of {@code personId}, if any. */
    default Optional<Person> delegateOf(String personId) {
        return find(personId).map(Person::getDelegateId).flatMap(this::find);
    }

    /** Agents of a resolver team, ordered by id. */
    List<Person> agentsOf(String team);

    default String nameOf(String id) {
        return find(id).map(Person::getName).orElse(id);
    }
}
