package io.zerohop.triage.people;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface PersonRepository extends JpaRepository<Person, String> {
    List<Person> findByTeamOrderByIdAsc(String team);
}
