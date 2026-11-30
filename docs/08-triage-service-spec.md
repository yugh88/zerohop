# 08 · triage-service: implementation specification (Java 21 · Spring Boot 3)

This is the build contract for `triage-service/`. Claude Code implements it phase by phase (see `BUILD_PROMPT.md`). If something here conflicts with docs 03–05, **those docs win on behaviour**; this doc wins on structure and names.

## 1. Build setup

`triage-service/pom.xml`
- Parent `org.springframework.boot:spring-boot-starter-parent:3.3.5`; `java.version` 21; groupId `io.zerohop`, artifactId `triage-service`.
- Dependencies (versions managed by the Boot BOM unless shown):
  - `spring-boot-starter-web`, `-validation`, `-data-jpa`, `-security`, `-oauth2-resource-server`, `-actuator`, `-aop`
  - `org.flywaydb:flyway-core`, `org.flywaydb:flyway-database-postgresql`
  - `org.postgresql:postgresql` (runtime), `com.h2database:h2` (runtime; used for tests and the `demo` quick-start)
  - `org.springframework.kafka:spring-kafka`
  - `io.micrometer:micrometer-registry-prometheus`
  - `io.github.resilience4j:resilience4j-spring-boot3:2.2.0`
  - `org.springdoc:springdoc-openapi-starter-webmvc-ui:2.6.0`
  - `net.logstash.logback:logstash-logback-encoder:8.0`
  - test: `spring-boot-starter-test`, `spring-security-test`, `com.tngtech.archunit:archunit-junit5:1.3.0`
- Resources: keep `src/main/resources` **and** add `${project.basedir}/../contracts` as a resource directory (includes `taxonomy.json`, `demo-seed.json`). One source of truth shared with ml-service.
- Plugins: `spring-boot-maven-plugin`, `maven-surefire-plugin` (unit tests), `maven-failsafe-plugin` (`*IT.java`), `jacoco-maven-plugin` (fail under 80% line coverage for packages `routing`, `workflow`, `approvals`).
- Add the Maven Wrapper (`mvn wrapper:wrapper -Dmaven=3.9.9`) so CI and other machines build the same way.

## 2. Package layout (bounded contexts, enforced with ArchUnit)

```
io.zerohop.triage
├── TriageApplication.java
├── config/          SecurityConfig, DemoAuthFilter, WebConfig(CORS), ClockConfig, JacksonConfig, OpenApiConfig, KafkaConfig(@ConditionalOnProperty)
├── taxonomy/        Taxonomy, TaxonomyLoader (reads classpath:taxonomy.json), records: Team, Category, Intent, FieldDef, ApprovalRule
├── people/          Person (entity), PersonRepository, Directory (port) + JpaDirectory, CurrentUser (resolves principal → Person)
├── ml/              MlClient (port) + HttpMlClient (RestClient + @CircuitBreaker/@Retry), DTOs: Classification, ScoredIntent, Term, KbArticle, Similarity
├── routing/         DecisionPolicy (pure), Decision (record), DecisionType enum, SafetyRules, ExperimentAssigner, PilotSettings(service over settings)
├── intake/          IntakeService, AnalysisStore (analyses table), DuplicateDetector, IntakeController
├── diagnostics/     IdentityPort, EndpointPort, SimulatedIdentityAdapter, SimulatedEndpointAdapter, DiagnosticsService, Finding, RoutingCorrection
├── workflow/        Ticket, TicketStatus, TicketEvent, TicketRepository, TicketEventRepository, StateMachine, TicketService, AssignmentService, SlaPolicy, TicketController, TicketQueryService
├── approvals/       Approval, ApprovalRepository, ApprovalService, SodPolicy, ProvisioningPort, SimulatedProvisioningAdapter, ApprovalTimers, ApprovalController
├── events/          OutboxEvent, OutboxRepository, EventRecorder, OutboxRelay, DomainEventPublisher (Kafka + in-process)
├── analytics/       KpiService, Stats (Welch/z, bootstrap, normal CDF), DriftService (PSI), DashboardController
├── admin/           Setting, SettingRepository, AdminController, AuditedSettingsService
├── seed/            DemoDataSeeder (@Profile("demo"))
└── common/          ApiError handling (@RestControllerAdvice → ProblemDetail), IdempotencyFilter, Json helpers
```
ArchUnit rules: `routing` depends on nothing but `taxonomy` and `ml` DTOs (pure policy). Controllers live only in `*Controller`. No package depends on `seed`. Domain packages never import `config`.

## 3. Database (Flyway `src/main/resources/db/migration/V1__init.sql`)

Must run on PostgreSQL 16 and on H2 in `MODE=PostgreSQL`. Use `jsonb` on PostgreSQL. For H2 compatibility, map JSON columns as `text` holding JSON, through a JPA `AttributeConverter<Map<String,Object>,String>` (`JsonMapConverter`) and `JsonListConverter`. **Decision:** columns are declared `text` in V1 so the same migration runs on both. A `V2__pg_jsonb.sql` placed in `db/migration-pg` (only on the PostgreSQL profile's `spring.flyway.locations`) converts them to `jsonb` with `USING col::jsonb`.

```sql
create table people (
  id varchar(32) primary key, name varchar(120) not null, email varchar(160) not null,
  roles text not null,               -- JSON array
  team varchar(40), manager_id varchar(32) references people(id), site varchar(60), title varchar(80)
);
create table tickets (
  id bigserial primary key,
  requester_id varchar(32) not null references people(id),
  text text not null,
  selected_category varchar(40) not null,
  intent varchar(40), category varchar(40) not null, team varchar(40) not null,
  status varchar(24) not null, arm varchar(12) not null,
  pilot boolean not null default false, privileged boolean not null default false,
  routing_decision varchar(24) not null,
  prediction text, fields text, diagnostics text,          -- JSON
  assignee_id varchar(32) references people(id),
  priority int not null default 3,
  reroute_count int not null default 0, reopen_count int not null default 0, duplicate_count int not null default 0,
  outcome varchar(40), csat int,
  created_at timestamp with time zone not null, updated_at timestamp with time zone not null,
  first_assigned_at timestamp with time zone, resolved_at timestamp with time zone, closed_at timestamp with time zone,
  sla_due_at timestamp with time zone,
  idempotency_key varchar(64) unique,
  seeded boolean not null default false,
  showcase boolean not null default false,   -- V7: hand-written persona requests; ignored by KPIs, drift, expected work
  version int not null default 0
);
create index ix_tickets_team_status on tickets(team, status);
create index ix_tickets_requester_created on tickets(requester_id, created_at);
create index ix_tickets_created on tickets(created_at);
create table ticket_events (
  id bigserial primary key, ticket_id bigint not null references tickets(id),
  at timestamp with time zone not null, actor_id varchar(32) not null, type varchar(40) not null, data text
);
create index ix_events_ticket on ticket_events(ticket_id);
create index ix_events_at on ticket_events(at);
create table approvals (
  id bigserial primary key, ticket_id bigint not null references tickets(id),
  approver_id varchar(32) not null references people(id),
  action varchar(120) not null, status varchar(16) not null,
  escalation_level int not null default 0,
  requested_at timestamp with time zone not null, reminded_at timestamp with time zone,
  decided_at timestamp with time zone, reason text, checks text
);
create index ix_approvals_approver_status on approvals(approver_id, status);
create table outbox (
  id bigserial primary key, event_id varchar(36) not null unique, aggregate_id bigint not null,
  type varchar(60) not null, payload text not null,
  created_at timestamp with time zone not null, published_at timestamp with time zone, attempts int not null default 0
);
create index ix_outbox_unpublished on outbox(published_at);
create table settings (key varchar(60) primary key, value text not null, updated_at timestamp with time zone not null, updated_by varchar(32) not null);
create table reroute_feedback (
  id bigserial primary key, ticket_id bigint not null references tickets(id), at timestamp with time zone not null, by_id varchar(32) not null,
  from_team varchar(40) not null, to_team varchar(40) not null, from_intent varchar(40), to_intent varchar(40),
  reason varchar(40) not null, text text not null, routing_decision varchar(24) not null, model_confidence double precision
);
create table analyses (
  id varchar(36) primary key, requester_id varchar(32) not null, text text not null, selected_category varchar(40),
  result text not null, created_at timestamp with time zone not null
);
```
`Ticket.ref` is computed: `"ZH-" + (10000 + id)`.

## 4. Routing: exact rules

### 4.1 `ExperimentAssigner`
`arm(employeeId) = (first 8 hex chars of SHA-256(salt + ":" + employeeId) as unsigned int) % 10000 < treatmentShare*10000 ? TREATMENT : CONTROL`. Default salt `zerohop-pilot-1`, share `0.5`. **Must match** `ml-service/zerohop_ml/seed_export.py::arm_for`. Unit test: `u-emp-6 → TREATMENT`, `u-emp-1 → CONTROL`.

### 4.2 `SafetyRules`
Case-insensitive regex on the text: `phishing|malware|ransomware|virus|hacked|compromised|suspicious (email|link)|data (leak|breach)` → `RULE`, team `security_ops`, priority 1, never auto-resolved.

### 4.3 `DecisionPolicy.decide(DecisionInput) → Decision` (pure function, no I/O)
Input: `text, selectedCategory, arm, Optional<Classification>, Map<String,Mode> modes, boolean killSwitch, Map<String,Double> thresholdOverrides, Taxonomy`.
Output record `Decision(type, intent, team, options[], inPilot, reason)`.

```
1. SafetyRules match                                   -> RULE(security_ops)
2. killSwitch || arm == CONTROL                         -> LEGACY(team = taxonomy.legacyTeam(selectedCategory))
3. classification empty                                 -> LEGACY, reason "ml_unavailable"
4. top = c.intent ; inPilot = taxonomy.intent(top).pilot || pilotCategories.contains(selectedCategory)
   if !inPilot                                          -> LEGACY, reason "out_of_scope" (prediction still stored)
5. mode = modes[ category of top if pilot else selectedCategory ]
   if mode == LEGACY || mode == SHADOW                  -> LEGACY, reason "shadow"
6. threshold = max(c.threshold, thresholdOverrides.getOrDefault(top, 0))
   above = c.confidence >= threshold && c.evidenceTokens >= 3
   if above                                             -> AUTO(top, team(top)); if mode == ASSIST -> TRIAGE with suggestion top, reason "assist"
7. options = askOptions(c)   // top entries with p >= 0.05 (max 3) + pilot siblings of top (same category), dedup, max 4
   if options.size >= 2                                 -> ASK(options)
   if options.size == 1 && c.confidence >= 0.90         -> AUTO(top)
8.                                                      -> TRIAGE(team service_desk), suggestions = c.top
```
`POST /api/tickets` with `confirmedIntent` (answer to ASK) → `DISAMBIGUATED`, intent = confirmedIntent (must be one of the analysis' options, else 400), team = team(intent).

### 4.4 Diagnostics corrections (`DiagnosticsService`, after the decision, treatment arm only)
Simulated adapters are **deterministic per employee** (hash-based) so demos are repeatable:
- Identity: `accountLocked` (true for ~5%), `vpnGroups` (empty for ~35%; **`u-emp-6` has none**, which sets up the demo "VPN won't connect → actually needs access"), `mfaEnrolled` (~92%), `vpnClientVersion`.
- Endpoint: `cpuPct, memoryPct, diskFreePct, uptimeDays, pendingUpdates, batteryHealthPct, thermalShutdowns7d`.

| Intent | Condition | Correction / finding |
|---|---|---|
| vpn_connectivity | `vpnGroups` empty | → `vpn_new_access` (privileged flow); finding "No VPN entitlement on account" |
| vpn_connectivity, vpn_mfa | `accountLocked` | → `password_reset`; finding "Account locked" |
| vpn_mfa | `!mfaEnrolled` | finding "No MFA method registered", recommend MFA re-registration |
| laptop_slow | `batteryHealthPct < 60 || thermalShutdowns7d >= 3` | → `laptop_hardware`; finding with values |
| laptop_slow | `uptimeDays > 14` | recommend restart |
| laptop_slow, laptop_disk | `diskFreePct < 10` | recommend disk clean-up (self-service) |
| laptop_slow | `pendingUpdates > 0` | recommend install updates |

Each correction writes event `intent_corrected {from, to, evidence}` and is shown on the ticket.

## 5. Workflow

### 5.1 State machine (`StateMachine.assertAllowed(from, to)`, illegal → 409)
```
TRIAGE            -> QUEUED, AWAITING_APPROVAL, CANCELLED, RESOLVED
QUEUED            -> IN_PROGRESS, QUEUED(reroute), TRIAGE, AWAITING_APPROVAL, CANCELLED, RESOLVED
IN_PROGRESS       -> AWAITING_EMPLOYEE, AWAITING_APPROVAL, RESOLVED, QUEUED(reroute), TRIAGE
AWAITING_EMPLOYEE -> IN_PROGRESS, QUEUED, CANCELLED
AWAITING_APPROVAL -> FULFILLING, RESOLVED(denied), CANCELLED
FULFILLING        -> RESOLVED, QUEUED(provisioning failed)
RESOLVED          -> CLOSED, QUEUED(reopen)
CLOSED, SELF_RESOLVED, CANCELLED -> (terminal)
```

### 5.2 Ticket creation (`TicketService.create`)
1. Load the analysis (if `analysisId`) or run the analysis inline; **always re-run `DecisionPolicy` server-side**.
2. Validate required fields of the final intent (400 with field errors).
3. Status: RULE/AUTO/DISAMBIGUATED/LEGACY → `QUEUED` at team; TRIAGE → `TRIAGE`; if final intent is privileged **and** arm is treatment → create approval (5.4) and status `AWAITING_APPROVAL`.
4. `AssignmentService`: least-loaded agent in the team (count of IN_PROGRESS + QUEUED assigned), ties by id. Set `first_assigned_at`.
5. `SlaPolicy`: priority 1 → 4 h, 2 → 8 h, 3 → 24 h, 4 → 72 h (`sla_due_at`).
6. Events: `created`, `classified` (prediction snapshot incl. model version), `routed {team, intent, decision, reason}`, optional `intent_corrected`, `diagnostics_attached`, `approval_requested`.
7. Idempotency: header `Idempotency-Key` (UUID). Repeat → return the existing ticket with 200.

### 5.3 Actions: `POST /api/tickets/{id}/actions/{action}`, body includes `version`
| Action | Who | Effect |
|---|---|---|
| `claim` | agent of ticket team | assignee = me; QUEUED → IN_PROGRESS |
| `request-info {message}` | assignee | → AWAITING_EMPLOYEE; event with message |
| `reply {message}` | requester | AWAITING_EMPLOYEE → IN_PROGRESS (or QUEUED if unassigned) |
| `comment {message}` | requester, agents of team | event only |
| `triage {intent}` | service_desk agent | TRIAGE → route to team(intent) (or approval if privileged); stores feedback row with reason `triaged` |
| `reroute {toTeam, toIntent?, reason, note?}` | agent of current team | reason must be a `rerouteReasons` key; `reroute_count++`; → QUEUED at new team; unassign; **insert `reroute_feedback`**; event `rerouted` |
| `resolve {resolution}` | assignee | → RESOLVED, `resolved_at` |
| `confirm {csat?}` | requester | RESOLVED → CLOSED, `closed_at`, csat 1..5 |
| `reopen {reason}` | requester, within 7 days of resolve | RESOLVED/CLOSED → QUEUED at last team, `reopen_count++`, clear `resolved_at` |
| `cancel` | requester | open states → CANCELLED |

`allowedActions` in `TicketView` is computed from role + status, so the UI shows only valid buttons.

### 5.4 Approvals (`ApprovalService`)
- Create: approver = requester's `manager_id`. No manager → ticket to `TRIAGE` with event `approver_missing`. `checks` = `{activeEmployee, managerFound, alreadyMember, profileAllowed}` from IdentityPort, shown to the approver. If `alreadyMember` → no approval needed; resolve with outcome `already_entitled`.
- Decide: only `approver_id` may decide; SoD (`SodPolicy`): approver ≠ requester, approver ≠ assignee → 403 otherwise. `deny` requires a reason.
- Approve → status FULFILLING → `ProvisioningPort.grant(ticketId, action, idempotencyKey = "approval-" + id)` → RESOLVED (outcome `access_granted`). Failure → QUEUED at `iam_access`, event `provisioning_failed`.
- `ApprovalTimers` (`@Scheduled(cron = "0 */15 * * * *")`, idempotent conditional updates): pending > 8 h and `reminded_at` null → event `approval_reminded`; pending > 24 h → approver = approver's manager, `escalation_level++`, event `approval_escalated`.
- `AutoCloseJob`: RESOLVED > 72 h → CLOSED, outcome `auto_closed`.
- All timings come from `zerohop.workflow.*` properties and the injected `Clock` (tests use a fixed/mutable clock).

### 5.5 Duplicate detection (`DuplicateDetector`)
Candidates: requester's tickets created in the last 7 days that are open or resolved (max 20). `MlClient.similar` → keep `score ≥ 0.55`. Shown on the analysis. If the employee chooses "Add to this ticket" → `POST /api/tickets/{id}/followups {text}`: event `followup`, `duplicate_count++`, reopens if RESOLVED.

## 6. REST API (all under `/api`, JSON, errors as RFC 7807 ProblemDetail)

| Method & path | Role | Purpose |
|---|---|---|
| `GET /me` | any | current person + roles + arm |
| `GET /demo/personas` | public in `demo` only | list of demo personas for the switcher |
| `GET /taxonomy` | any | categories, intents (with fields), teams, reroute reasons |
| `POST /intake/analyze` | employee | `{text, selectedCategory?}` → AnalyzeResponse |
| `POST /intake/self-resolved` | employee | `{analysisId, articleId}` → ticket with status SELF_RESOLVED (counts in KPIs) |
| `POST /tickets` | employee | create (see 5.2) |
| `GET /tickets?scope=mine\|team\|triage\|all&status=&q=&page=&size=` | role-filtered | paged list |
| `GET /tickets/{id}` | owner / team agent / admin | TicketView |
| `POST /tickets/{id}/actions/{action}` | see 5.3 | state change |
| `POST /tickets/{id}/followups` | requester | merge a repeat contact |
| `GET /approvals?status=pending` | approver | my approval inbox |
| `POST /approvals/{id}/decision` | approver | `{decision: approve\|deny, reason?}` |
| `GET /dashboard/summary?category=&from=&to=` | admin, analyst | KPIs by arm + effects with CI and p-value |
| `GET /dashboard/timeseries?metric=&category=` | admin, analyst | weekly series for baseline/control/treatment |
| `GET /dashboard/model` | admin, analyst | decision mix, coverage, precision proxy, PSI, thresholds, model eval |
| `GET /dashboard/routing` | admin, analyst | hand-off matrix (fromTeam→toTeam), selected-category × final-team matrix |
| `GET /admin/settings` · `PUT /admin/settings` | admin | modes, kill switch, threshold overrides, treatment share (audited) |

AnalyzeResponse:
```json
{
  "analysisId": "uuid", "decision": "AUTO|ASK|TRIAGE|LEGACY|RULE", "reason": "string",
  "arm": "TREATMENT", "inPilot": true, "mlAvailable": true,
  "prediction": {"intent": "vpn_connectivity", "intentLabel": "VPN not connecting", "confidence": 0.97, "threshold": 0.81,
                 "evidenceTokens": 4, "top": [{"intent": "...", "label": "...", "p": 0.97}],
                 "explanation": [{"term": "anyconnect", "weight": 1.2}], "modelVersion": "tfidf-lr+svm-..."},
  "routedTeam": {"key": "network_ops", "label": "Network Operations"},
  "question": {"prompt": "Which is closest to your situation?", "options": [{"intent": "vpn_new_access", "label": "I need VPN access I don't have yet"}]},
  "fields": [{"key": "network", "label": "...", "kind": "select", "options": ["..."], "required": true}],
  "privileged": false,
  "guidedFixes": [{"id": "KB-101", "title": "...", "steps": ["..."], "selfService": {"action": "network_reset", "label": "..."}, "score": 0.81}],
  "duplicates": [{"ticketId": 12, "ref": "ZH-10012", "text": "...", "status": "queued", "score": 0.71}]
}
```
In the CONTROL arm, analyze returns `decision: LEGACY` with no guidedFixes, question or prediction exposed (prediction stored server-side only). The UI then shows today's category-picker experience.

## 7. Analytics (`KpiService`, `Stats`, `DriftService`)
- Periods: **baseline** = `created_at < pilotStart` (setting, from the seed or set at go-live); **pilot** = after, split by `arm`.
- Population: tickets whose `category` (intent-based) **or** `selected_category` is a pilot category (doc 03, section 3).
- Metrics exactly as doc 05 M1–M6. Resolution hours = `resolved_at - created_at` (SELF_RESOLVED uses `resolved_at`). Repeat = reopen_count>0 OR duplicate_count>0 OR (same requester, same intent, created within 7 days after the previous one).
- Effects: for M1, compare log-hours treatment vs control with a Welch z-approximation (n > 30) plus a percentile bootstrap 95% CI of the mean difference (1,000 resamples, seeded RNG). For proportions, a two-proportion z-test. `Stats.normalCdf` via the Abramowitz–Stegun erf approximation. Unit-test against known values.
- `DriftService`: PSI = Σ (a−e)·ln(a/e) over intents, a = last-7-day predicted mix (treatment), e = model class priors from `GET /v1/model`; ε = 1e-4 smoothing. Flag > 0.2.
- Precision proxy = share of AUTO/DISAMBIGUATED tickets resolved with `reroute_count = 0`.

## 8. Configuration (`application.yml` + profiles)
```yaml
zerohop:
  ml.base-url: ${ML_BASE_URL:http://localhost:8000}
  experiment: { salt: zerohop-pilot-1, treatment-share: 0.5 }
  workflow: { approval-reminder: PT8H, approval-escalate: PT24H, auto-close: PT72H, duplicate-window: P7D, duplicate-threshold: 0.55 }
  kafka: { enabled: false, topic: zerohop.ticket-events.v1 }
  cors-origins: http://localhost:5173
resilience4j.circuitbreaker.instances.ml: { sliding-window-size: 20, failure-rate-threshold: 50, wait-duration-in-open-state: 30s }
resilience4j.retry.instances.ml: { max-attempts: 2, wait-duration: 100ms }
management.endpoints.web.exposure.include: health,info,prometheus
```
Profiles: `demo` (H2 file DB `./data/zerohop`, demo auth header, seeder on), `pg` (PostgreSQL via `SPRING_DATASOURCE_*`, Flyway locations incl. `db/migration-pg`), `prod` (OIDC resource server; refuses to start with `demo`), `kafka` (sets `zerohop.kafka.enabled=true`).

## 9. Demo seeder (`DemoDataSeeder`, profile `demo`, runs if `tickets` is empty)
Read `classpath:demo-seed.json` (Jackson streaming or a plain tree; 3.6 MB is fine). Insert people, tickets (mark `seeded=true`, keep the seed's `id`s and reset the sequence after: `ALTER TABLE tickets ALTER COLUMN id RESTART WITH max+1` on H2, `setval` on PG), events, approvals. Set settings `pilotStart` = seed `pilotStart`, `modes` = `{vpn_access: AUTO, laptop_performance: AUTO}`, `killSwitch` = false. Must finish in < 15 s (batch inserts; `hibernate.jdbc.batch_size=500`). Then `PersonaShowcase` adds three hand-written requests (`showcase=true`, off with `zerohop.seed.showcase=false`) so personas open to work in progress: Ananya's Engineering lab VPN waiting for Erik's approval, Ananya's account lock-out resolved and waiting for her confirmation (outside the pilot), and Priya's VPN drops with a question from Rahul. Measurement ignores them.

## 10. Tests (minimum set; all must pass with `./mvnw verify`)
- `ExperimentAssignerTest`: known ids → arms; distribution of 10k ids within 50% ± 2%.
- `DecisionPolicyTest` (parameterised): every branch in 4.3, including kill switch, control arm, ml absent, out of scope, shadow, assist, override raising threshold, evidence < 3 → ASK, single option ≥ 0.9 → AUTO, triage.
- `SafetyRulesTest`.
- `StateMachineTest`: every allowed and a sample of forbidden transitions.
- `DiagnosticsServiceTest`: each correction rule; `u-emp-6` VPN connectivity → vpn_new_access.
- `ApprovalServiceTest`: SoD violations → 403; approve → provisioning called once (idempotent on retry) → RESOLVED; provisioning failure → QUEUED at iam_access; deny requires reason; reminder at 8 h and escalation at 24 h with a mutable Clock; already-member short-circuit.
- `TicketServiceTest`: required-field validation; idempotency key; reroute requires a valid reason and writes `reroute_feedback`; reopen window.
- `StatsTest`: normalCdf(1.96) ≈ 0.975; bootstrap CI contains the true difference on synthetic data; PSI of identical distributions = 0.
- `HttpMlClientTest` (MockRestServiceServer): happy path; timeout → circuit opens → fallback LEGACY.
- `IntakeFlowIT` (`@SpringBootTest`, H2, ml-client stubbed): analyze → create → claim → resolve → confirm, with events and outbox rows in order.
- `ApprovalFlowIT`: VPN new access from `u-emp-6` → manager inbox → approve → resolved; outbox contains the `approval_decided` event.
- `SecurityIT`: employee can't read another employee's ticket (403); agent can't act on another team's ticket; demo header rejected without the `demo` profile.
- `ArchitectureTest` (ArchUnit) rules from section 2.
- `OutboxRelayIT`: unpublished rows are published once and marked; Kafka disabled → in-process listener receives them.
- `DemoSeederIT`: seed loads, counts match file (plus the showcase), KPI summary returns treatment mean < control mean for both pilot categories.
- `PersonaShowcaseIT`: each showcase request can be acted on through the API (Erik approves → provisioned, Ananya confirms → closed, Priya replies → back to Rahul), and the dashboard is identical with the showcase rows moved out of the pilot.
