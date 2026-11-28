# 07 · System architecture

## 1. Context

```mermaid
flowchart TB
  emp[Employee<br/>browser] --> web
  agent[Resolver agent] --> web
  appr[Approver<br/>line manager] --> web
  admin[Pilot lead / analyst] --> web
  web[web<br/>React + TypeScript SPA] -->|REST /api| core
  core[triage-service<br/>Java 21 · Spring Boot 3] -->|REST, 800 ms timeout,<br/>circuit breaker| ml[ml-service<br/>Python · FastAPI · scikit-learn]
  core --> pg[(PostgreSQL 16<br/>tickets, events, approvals, outbox)]
  core -->|outbox relay| kafka[[Kafka topic<br/>zerohop.ticket-events.v1]]
  kafka --> itsm[Existing ITSM tool<br/>ticket mirror]
  kafka --> notif[Notification service<br/>Teams / email]
  kafka --> lake[Analytics / data lake]
  core -->|read| idp[Directory / IAM API]
  core -->|read| mdm[Endpoint management API]
  core -->|write, only after approval| prov[Provisioning API<br/>VPN group membership]
  prom[Prometheus + Grafana] -.scrape /actuator/prometheus, /metrics.-> core & ml
```

External systems (directory, endpoint management, provisioning, ITSM) sit behind **ports** (Java interfaces) with simulated adapters for the pilot demo. Real adapters are added per environment without touching domain code (hexagonal architecture).

## 2. Containers and responsibilities

| Container | Stack | Owns | Scales by |
|---|---|---|---|
| `web` | React 18, TypeScript, Vite, React Router, TanStack Query | UI only; no business rules | Static files on nginx/CDN |
| `triage-service` | Java 21, Spring Boot 3.3, Spring Web, Data JPA, Security, Validation, Actuator, Micrometer, Flyway, Resilience4j, Spring Kafka, springdoc | Tickets, decision policy, workflow/state machine, approvals + SoD, diagnostics ports, dedupe orchestration, outbox, KPIs, RBAC | Stateless replicas behind a K8s Service; HPA on CPU/RPS |
| `ml-service` | Python 3.12, FastAPI, scikit-learn | Classifier, calibration, thresholds, conformal sets, KB search, similarity | Stateless replicas; model baked into the image (immutable, versioned) |
| PostgreSQL | 16 | System of record | Vertical first; read replica for dashboards if needed |
| Kafka | 3.x (topic, 6 partitions, key = ticketId) | Event distribution to other systems | Partitions |

**Why two services and not microservices per domain:** a 3-person pilot team can run one Java service plus one ML service. Bounded contexts (intake, routing, workflow, approvals, analytics) are **packages with enforced boundaries inside `triage-service`** (ArchUnit test). Each can be split out later if load or team structure requires it. ML is separate because it has a different runtime, release cadence (weekly retrain) and failure mode. It must be able to fail without stopping the desk.

## 3. Key flows

### 3.1 Intake → auto-route (happy path)
```mermaid
sequenceDiagram
  participant W as web
  participant T as triage-service
  participant M as ml-service
  participant D as PostgreSQL
  W->>T: POST /api/intake/analyze {text, selectedCategory}
  T->>M: POST /v1/classify {text}
  M-->>T: intent, confidence, threshold, aboveThreshold, top, conformalSet, evidenceTokens, explanation
  par
    T->>M: POST /v1/kb/search {text, intentProbs}
  and
    T->>D: requester's open/recent tickets (7 days)
    T->>M: POST /v1/similar {text, candidates}
  end
  T-->>W: decision (AUTO|ASK|TRIAGE|LEGACY|RULE), fields, guided fixes, duplicates, explanation
  W->>T: POST /api/tickets {text, selectedCategory, confirmedIntent?, fields, analysisId}
  T->>T: DecisionPolicy (re-evaluated server-side, never trusts client decision)
  T->>T: Diagnostics -> may correct intent (e.g. not in VPN group -> vpn_new_access)
  T->>D: INSERT ticket + ticket_events + outbox (one transaction)
  T-->>W: 201 ticket {ref, status, team, timeline}
```

### 3.2 Privileged request (VPN new access)
```mermaid
sequenceDiagram
  participant E as Employee
  participant T as triage-service
  participant A as Approver (manager)
  participant P as Provisioning port
  E->>T: create ticket (intent vpn_new_access)
  T->>T: pre-checks: active? manager? already member? profile allowed?
  T->>T: Approval(pending, approver = manager, action = vpn.grant:<profile>) ; status AWAITING_APPROVAL
  Note over T: +8h reminder · +24h escalate to manager's manager (scheduled job, idempotent)
  A->>T: POST /api/approvals/{id}/decision {approve}
  T->>T: SoD check (approver != requester, != assignee; is assigned approver)
  T->>P: grant(ticketId, action) with idempotency key = approvalId
  P-->>T: ok
  T->>T: status FULFILLING -> RESOLVED ; events + outbox
  T-->>E: "Access granted - restart VPN client"
```
If provisioning fails, the ticket goes to the IAM queue (status `QUEUED`, event `provisioning_failed`). A human finishes the change and the approval stays valid.

### 3.3 Outbox relay
`@Scheduled(fixedDelay = 1s)`: `SELECT ... FROM outbox WHERE published_at IS NULL ORDER BY id LIMIT 100 FOR UPDATE SKIP LOCKED` (PostgreSQL; plain select on H2 in tests) → publish to Kafka (if enabled) and in-process listeners → set `published_at`. **At-least-once** delivery; consumers dedupe on `eventId`. `SKIP LOCKED` lets several replicas relay in parallel without double-sending.

## 4. Data model (PostgreSQL; Flyway `V1__init.sql` in docs/08 section 3)
`people` · `tickets` (current state, optimistic lock `version`) · `ticket_events` (append-only audit + KPI source) · `approvals` · `outbox` · `settings` (modes, kill switch, threshold overrides) · `reroute_feedback` (training signal) · `analyses` (short-lived intake analysis snapshots, 24 h TTL).

Indexes: `tickets(team, status)`, `tickets(requester_id, created_at)`, `tickets(created_at)`, `ticket_events(ticket_id)`, `ticket_events(at)`, `approvals(approver_id, status)`, `outbox(published_at) WHERE published_at IS NULL` (partial).

## 5. Capacity and scaling (sized honestly)
- Load: 12,000 tickets/week ≈ 2,400 per working day. Peak hour is about 15% of a day: **~360 tickets/hour ≈ 0.1 creates/s**. Intake analysis fires on typing (debounced 600 ms, ~5 calls per ticket) → **~0.5 RPS peak** on `/analyze`.
- Design target: **100× headroom → 50 RPS analyze, 10 RPS create** at p99 < 300 ms. One `triage-service` replica (2 vCPU) handles that. We run **3 replicas for availability, not throughput**.
- ml-service: ~1–3 ms per classification on CPU. One worker does >300 RPS. Run 2 replicas (2 workers each).
- PostgreSQL: ~10k ticket rows/week + ~8 events/ticket → ~5 M event rows/year. Trivial for one instance with the indexes above. Partition `ticket_events` by month when > 50 M rows.
- **What would actually break first:** approver throughput and agent capacity, not software. That's why approvals have reminders, escalation and a per-approver dashboard.

## 6. Service contract: triage-service → ml-service
See `ml-service/zerohop_ml/api.py`. The Java client (`MlClient`) uses `RestClient` with connect timeout 300 ms, read timeout 800 ms, Resilience4j circuit breaker `ml` (50% failure rate over a 20-call window → open for 30 s) and retry ×1 for `/v1/classify` only. **Fallback = LEGACY routing + log `ml_unavailable` event.** The desk never stops because the model is down.

## 7. Resilience summary
| Failure | Behaviour |
|---|---|
| ml-service down/slow | Circuit opens → LEGACY routing; banner on Ops page; metric `zerohop_ml_fallback_total` |
| Kafka down | Outbox keeps accumulating; relay retries with backoff; no data loss |
| Provisioning API fails | Ticket to IAM queue, event `provisioning_failed`; approval preserved |
| Directory lookup fails | Approval goes to Service Desk triage for manual approver assignment |
| Two agents act on one ticket | Optimistic lock → 409 Conflict with ProblemDetail; UI reloads the ticket |
| Duplicate submit (double click) | `Idempotency-Key` header on `POST /api/tickets` (unique per analysis) |
| Bad model release | Promotion gate; image tags pinned; Helm rollback |

## 8. Security
- **AuthN:** production uses OIDC (corporate IdP) through the Spring Security OAuth2 resource server (JWT; roles from a claim). Dev/demo uses the `X-Demo-User` header resolved against `people`, enabled **only** with profile `demo` (startup fails if `demo` is combined with `prod`).
- **AuthZ:** method-level `@PreAuthorize`. Employees see only their own tickets; agents see their team's queue; approvers see approvals assigned to them; admin/analyst see dashboards and settings.
- **Data:** PII redaction before text goes to features or training exports; TLS everywhere; secrets from Kubernetes Secrets/Vault; no external API calls with ticket text.
- **Audit:** every state change, approval, provisioning call and setting change is an immutable `ticket_events` / audit row.
- **Supply chain:** dependency scanning (OWASP dependency-check / `pip-audit`), image scanning in CI, non-root containers, read-only root FS.

## 9. Observability
- **Metrics:** Micrometer → Prometheus: request latency histograms, `zerohop_routing_decisions_total{decision,category}`, `zerohop_reroutes_total{reason}`, `zerohop_approvals_pending`, `zerohop_ml_fallback_total`, `zerohop_outbox_lag_seconds`. ml-service exposes its own `/metrics`.
- **Logs:** JSON (Logback encoder) with `traceId`, `ticketId`, `actor`; never full ticket text at INFO level.
- **Traces:** OpenTelemetry Java agent (env-configured); W3C trace context propagated to ml-service.
- **Alerts:** precision proxy < 95% (category), PSI > 0.2, outbox lag > 60 s, ml fallback rate > 5%, approval P90 > 24 h.

## 10. Deployment
- `deploy/docker-compose.yml` for local: postgres, kafka (KRaft single node), ml-service, triage-service, web, prometheus, grafana.
- `deploy/helm/zerohop`: Deployments (triage ×3, ml ×2, web ×2), Services, Ingress, HPA, PodDisruptionBudgets, ConfigMap (taxonomy), Secret refs, ServiceMonitor; liveness/readiness from Actuator.
- CI: `Jenkinsfile` (Ericsson's standard) **and** GitHub Actions (`.github/workflows/ci.yml`). Stages: lint → unit tests → integration tests → build images → scan → push → helm lint/template.
