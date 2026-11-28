package io.zerohop.triage.people;

import io.zerohop.triage.common.JsonListConverter;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "people")
public class Person {
    public static final String EMPLOYEE = "employee";
    public static final String AGENT = "agent";
    public static final String APPROVER = "approver";
    public static final String ADMIN = "admin";
    public static final String ANALYST = "analyst";

    @Id
    private String id;
    private String name;
    private String email;
    @Convert(converter = JsonListConverter.class)
    @Column(columnDefinition = "text")
    private List<String> roles = new ArrayList<>();
    private String team;
    @Column(name = "manager_id")
    private String managerId;
    private String site;
    private String title;
    @Column(name = "delegate_id")
    private String delegateId;

    protected Person() {
    }

    public Person(String id, String name, String email, List<String> roles, String team, String managerId, String site, String title) {
        this.id = id;
        this.name = name;
        this.email = email;
        this.roles = new ArrayList<>(roles);
        this.team = team;
        this.managerId = managerId;
        this.site = site;
        this.title = title;
    }

    public boolean hasRole(String role) {
        return roles != null && roles.contains(role);
    }

    /** Agent whose team is {@code teamKey}. */
    public boolean isAgentOf(String teamKey) {
        return hasRole(AGENT) && team != null && team.equals(teamKey);
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public String getEmail() { return email; }
    public List<String> getRoles() { return List.copyOf(roles); }
    public String getTeam() { return team; }
    public String getManagerId() { return managerId; }
    public String getSite() { return site; }
    public String getTitle() { return title; }
    /** Backup approver who takes pending approvals after 12 h (null = none named). */
    public String getDelegateId() { return delegateId; }
}
