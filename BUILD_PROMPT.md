# BUILD_PROMPT.md: paste this into Claude Code

> Open a terminal in the unzipped `zerohop/` folder, run `claude`, and paste everything below the line.
> Claude Code will read `CLAUDE.md` automatically. The prompt runs in phases. After each phase it runs the tests, commits and pushes.

---

You are building **ZeroHop**, a pilot employee-support routing system, in this repository. Work as a principal engineer: precise, test-first for policy code, and no shortcuts that break the constraints.

**Read first, in this order:** `CLAUDE.md`, `README.md`, `docs/03-solution-design.md`, `docs/04-automation-boundary.md`, `docs/05-success-measures.md`, `docs/07-architecture.md`, `docs/08-triage-service-spec.md`, `docs/09-web-ui-spec.md`, `contracts/taxonomy.json`, `ml-service/zerohop_ml/api.py`. The docs are the specification. Where they are silent, choose the simplest option consistent with them and note it in `docs/DECISIONS-LOG.md`.

**Rules for the whole job**
- Follow the non-negotiables and git rules in `CLAUDE.md`. Commits are authored by Yugh Juneja; **no Co-Authored-By or AI attribution lines**.
- Each phase ends with **all tests green**, then a commit, then a push. Never disable, skip or weaken a test to get green.
- If a tool is missing (JDK 21, Maven, Node 20+, Python 3.11+, Docker), say exactly what's missing and the install command (Homebrew on macOS: `brew install openjdk@21 maven node python@3.12`), then continue with the phases that don't need it.
- Use a task list. Keep a running `docs/DECISIONS-LOG.md` of any choice the docs didn't cover.

## Phase 0 · Repo and toolchain
1. Check `java -version` (21), `mvn -v` or plan the wrapper, `node -v` (≥ 20), `python3 --version` (≥ 3.11), `docker version` (optional), `gh auth status`.
2. `git config user.name "Yugh Juneja"` and `git config user.email "yugjuneja2003@gmail.com"` in this repo.
3. If the repo has no remote: `gh repo create zerohop --private --source . --remote origin --push`. If GitHub says `zerohop` already exists (I may have created it empty), check it's private (`gh repo view yugh88/zerohop --json visibility`), then `git remote add origin https://github.com/yugh88/zerohop.git && git push -u origin main`. If `gh` isn't logged in, run `gh auth login` and wait for me.
**Accept:** `git remote -v` shows the private repo; existing history is pushed.

## Phase 1 · Verify ml-service (already built)
`cd ml-service && python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]" && python -m zerohop_ml.ml.train && pytest -q`. Then start `uvicorn zerohop_ml.api:app --port 8000` and check `curl -s localhost:8000/v1/classify -H 'content-type: application/json' -d '{"text":"AnyConnect stuck on connecting"}'`.
**Accept:** 18 tests pass; classify returns `vpn_connectivity` with `aboveThreshold: true`. No commit needed unless something had to change.

## Phase 2 · triage-service skeleton (docs/08 sections 1–3, 8)
Maven project with the wrapper, `pom.xml` exactly as spec section 1 (Boot 3.3.5, Java 21), `../contracts` as a resource dir, `application.yml` + profiles `demo`, `pg`, `prod`, `kafka`. `TaxonomyLoader` reading `classpath:taxonomy.json`. Flyway `V1__init.sql` (spec section 3) + `db/migration-pg/V2__pg_jsonb.sql`. JPA entities and repositories with JSON converters, `Clock` bean, Actuator + Prometheus.
**Tests:** context loads on H2; `TaxonomyLoaderTest` (11 intents, 2 pilot categories, every intent's team exists).
**Accept:** `./mvnw verify` green; `./mvnw spring-boot:run -Dspring-boot.run.profiles=demo` starts and `/actuator/health` is UP.
**Commit:** `Add triage-service skeleton: Boot 3.3, Flyway schema, taxonomy loader`

## Phase 3 · Routing core (spec section 4.1–4.3), test-first
`ExperimentAssigner`, `SafetyRules`, `DecisionPolicy` (pure, no Spring), `Decision`, `DecisionType`, `Mode`.
**Tests:** `ExperimentAssignerTest` (u-emp-6 → TREATMENT, u-emp-1 → CONTROL, 10k ids split 50% ± 2%), `SafetyRulesTest`, `DecisionPolicyTest` covering **every** branch in 4.3.
**Commit:** `Add decision policy, safety rules and A/B assignment`

## Phase 4 · ML client and intake (spec sections 4.3, 5.5, 6)
`HttpMlClient` (RestClient, timeouts, Resilience4j circuit breaker + retry, fallback = empty), `AnalysisStore`, `DuplicateDetector`, `IntakeService.analyze`, `IntakeController` (`POST /api/intake/analyze`, `POST /api/intake/self-resolved`), `GET /api/taxonomy`. Control arm returns LEGACY with no guided fixes or prediction exposed.
**Tests:** `HttpMlClientTest` with `MockRestServiceServer` (happy path, timeout → fallback, circuit opens), `IntakeServiceTest` (AUTO, ASK, TRIAGE, control, ml down).
**Commit:** `Add intake analysis with ML client, circuit breaker and duplicate detection`

## Phase 5 · Workflow, diagnostics, outbox (spec sections 4.4, 5.1–5.3, 3.3 of doc 07)
`StateMachine`, `TicketService` (create with server-side re-decision, field validation, idempotency, assignment, SLA), all actions in 5.3, `reroute_feedback`, `DiagnosticsService` + simulated adapters (deterministic; `u-emp-6` has no VPN groups), `EventRecorder` (event + outbox in one transaction), `OutboxRelay` (SKIP LOCKED on PG; Kafka if enabled, else in-process), `TicketController`, `TicketQueryService` (paged, role-filtered), `followups`.
**Tests:** `StateMachineTest`, `TicketServiceTest`, `DiagnosticsServiceTest`, `OutboxRelayIT`, `IntakeFlowIT`.
**Commit:** `Add ticket workflow, diagnostics corrections and transactional outbox`

## Phase 6 · Approvals (spec section 5.4)
`ApprovalService`, `SodPolicy`, `ProvisioningPort` + simulated adapter (records grants; idempotent by key), `ApprovalTimers` (reminder 8 h, escalation 24 h), `AutoCloseJob`, `ApprovalController`.
**Tests:** `ApprovalServiceTest` (all cases in spec section 10), `ApprovalFlowIT` (u-emp-6 VPN request → Erik approves → RESOLVED, provisioning called once).
**Commit:** `Add privileged approval flow with SoD, escalation and automated provisioning`

## Phase 7 · Analytics, admin, demo seed (spec sections 7, 9)
`KpiService` (M1–M6 by arm and period), `Stats`, `DriftService`, `DashboardController` (summary, timeseries, model, routing), `AdminController` + audited settings (modes, kill switch, threshold overrides ≥ fitted), `DemoDataSeeder` loading `classpath:demo-seed.json`.
**Tests:** `StatsTest`, `KpiServiceTest`, `DemoSeederIT` (counts match; treatment mean < control mean for both pilot categories; seed loads in < 15 s).
**Commit:** `Add KPI analytics, drift monitor, admin settings and demo seeder`

## Phase 8 · Security and API polish (doc 07 section 8, spec section 6)
`SecurityConfig`: `demo` profile → `DemoAuthFilter` (`X-Demo-User`); `prod` → OAuth2 resource server (roles claim); startup fails if `demo` and `prod` are both active. `@PreAuthorize` per endpoint per the spec's role column. `GET /api/me`, `GET /api/demo/personas`. Global ProblemDetail handler (400 validation with field errors, 403, 404, 409 optimistic lock / illegal transition). `Idempotency-Key`. springdoc at `/swagger-ui.html`. JSON logging.
**Tests:** `SecurityIT` (cases in spec section 10), `ArchitectureTest` (ArchUnit), plus everything before. JaCoCo ≥ 80% on `routing`, `workflow`, `approvals`.
**Commit:** `Add security (demo header / OIDC), RBAC, ProblemDetail errors and OpenAPI`

## Phase 9 · Web UI (docs/09, all of it)
Vite + React + TS app in `web/` exactly per the spec: tokens, shell with persona switcher, Get help (treatment and control), My requests, Queue, Approvals, Pilot dashboard (hand-written SVG charts), Ops. Use the frontend-design skill if available. Keep it light, calm and minimal.
**Tests:** all acceptance checks in docs/09 section 6. `npm run build` with no TS errors; bundle < 200 kB gzip (report the size).
**Commit:** `Add web UI: intake, queue, approvals, pilot dashboard and ops`

## Phase 10 · Deploy and CI (doc 07 section 10)
- `triage-service/Dockerfile` (multi-stage: Maven build → `eclipse-temurin:21-jre`, non-root, healthcheck); `web/Dockerfile` (build → nginx serving the SPA, `/api` proxied to triage-service).
- `deploy/docker-compose.yml`: postgres:16, kafka (bitnami KRaft single node), ml-service, triage-service (`pg,kafka,demo`), web, prometheus (`deploy/prometheus.yml` scraping both services), grafana with a provisioned dashboard JSON for the doc 07 section 9 metrics.
- `deploy/helm/zerohop/`: Chart, values, Deployments (triage ×3, ml ×2, web ×2), Services, Ingress, HPA, PDB, ConfigMap (taxonomy), Secret refs, probes, ServiceMonitor. `helm lint` and `helm template` must pass if helm is installed.
- `Jenkinsfile` (lint → test → build images → scan → push → helm lint) and `.github/workflows/ci.yml` (jobs: ml-service pytest, triage-service `./mvnw verify`, web test+build).
- Root `Makefile`: `make test` (all three), `make demo` (start ml-service, triage-service demo profile, web dev server; print the URLs), `make seed` (regenerate demo-seed.json), `make analysis`.
**Accept:** `docker compose up --build` reaches healthy on all services (if Docker is available); `make test` green.
**Commit:** `Add Dockerfiles, docker-compose, Helm chart, Jenkinsfile and GitHub Actions`

## Phase 11 · End-to-end verification (do it for real)
Run `make demo` and walk this script in a browser (use any browser tool you have; otherwise curl the same API calls and say so):
1. Persona **Ananya (treatment)**: type "VPN won't connect from home since this morning". Expect the routing line → Network Ops. Submit → diagnostics correct it to *New VPN access* (no entitlement) → status *Awaiting approval* to Erik.
2. Ananya: type "vpn issue". Expect the one-question card. Choose an option, then the fields appear.
3. Ananya: type "my laptop is really slow and the fan is loud". Expect a guided fix → "That fixed it" → self-resolved.
4. Persona **Lars (control)**: sees the category picker only.
5. Persona **Erik (approver)**: inbox shows Ananya's request with pre-checks → Approve → ticket resolved, provisioning event present.
6. Persona **Rahul (Network agent)**: claim a ticket; Re-route can't be saved without a reason; re-route with a reason → feedback row exists.
7. Persona **Yugh (admin)**: dashboard shows treatment vs control with CIs for both categories; Ops → kill switch on → Ananya now gets LEGACY → kill switch off.
8. Stop ml-service → Ananya still submits (LEGACY fallback, no error shown to her) → start it again.
Fix everything that doesn't match, with tests for each bug. Take screenshots of each step into `docs/screenshots/` and add them to `README.md`.
**Commit:** `Verify end-to-end demo flow; add screenshots`

## Phase 12 · Finish
Run every test suite again from clean (`git clean -xfd` excluding `.venv`, then rebuild). Update `README.md` status table (everything built, with test counts). Tag `v1.0.0`, push the tag. Print a short summary: test counts per service, coverage, bundle size, anything left in `docs/DECISIONS-LOG.md`.
