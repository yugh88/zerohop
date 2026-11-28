# ZeroHop: route employee requests right the first time

A 3-month pilot design and build for a central employee support desk (case study, Ericsson). Today, requests are routed by a category the employee picks, which causes hand-offs, slow resolution and repeat contacts. ZeroHop reads what the request is *about*, asks one plain question when it isn't sure, attaches diagnostics, offers the fix when one exists, and automates everything around privileged approvals while keeping the approval itself human.

## The answer in one screen
| Case question | Answer | Where |
|---|---|---|
| 1. Which two categories? | **VPN access + Laptop performance.** 25% of volume but **31% of ticket-hours, 29% of misroutes, 31% of repeat contacts**. Rank #1 in **92%** of 20,000 random weightings of the criteria. One privileged and one non-privileged pattern, both owned by IT | `docs/01` |
| 2. How to find the causes? | 10-day discovery: process mining of assignment history, breakdown of resolution time, category-vs-resolving-team matrix, 400-ticket root-cause labelling with agreement check, shadowing and interviews, then a go/no-go | `docs/02` |
| 3. End-to-end approach | Free-text intake → calibrated classifier with abstention (auto / ask one question / human triage) → dynamic fields → guided fixes → diagnostics that can correct routing → pre-checked one-click approvals → automated provisioning → confirm-to-close; feedback loop from reason-coded re-routes | `docs/03` |
| 4. Automate vs human | Matrix of 17 decisions. Test: reversible + measurable + not privileged → automate. **Granting access stays human**; separation of duties enforced in code | `docs/04` |
| 5. Success measures | M1 resolution time · M2 misrouting · M3 repeat contacts · M4 unresolved guardrail · M5 zero-hand-off rate · M6 CSAT. Randomised A/B by employee; ~393 tickets/arm detects a 20% change | `docs/05` |
| 6. Risks and plan B | 12 risks with early signals; week-by-week diagnosis table; one-switch rollback | `docs/06` |

**Projected impact** (Monte Carlo, every assumption named and given a range): VPN **20 h → 10.1 h**, Laptop **22 h → 12.4 h**. Company-wide mean **17.05 h → 14.2 h** after the pilot, **10.7 h** after wave 2, **8.3 h** after wave 3 (P(< 10 h) > 99%). A two-category pilot can't reach the company-wide < 10 h target alone (41% of all ticket-hours must go). It proves the mechanism that gets there.

**Model** (synthetic history calibrated to the case table): in the pilot categories, **84%** of tickets are auto-routed with a **1.6%** wrong-team rate, against **32%** misrouting today. 87% of pilot-type tickets hidden in "Other / unclear" are caught. Accuracy is 94.6% against a 96.6% ceiling, because the remaining tickets are genuinely ambiguous, and for those the system asks instead of guessing.

## Architecture
```
web (React/TS) ──► triage-service (Java 21 · Spring Boot 3) ──► ml-service (Python · FastAPI · scikit-learn)
                         │  PostgreSQL (tickets, append-only events, approvals, outbox)
                         └► Kafka (ticket events → ITSM mirror, notifications, analytics)
```
Ericsson-aligned: Java/Spring Boot core, Python for ML, Kubernetes/Helm, Kafka, PostgreSQL, Prometheus/Grafana, Jenkins. Details and design decisions: `docs/07-architecture.md`, `docs/adr/`.

## Status (v1.0.0)
| Part | Status |
|---|---|
| `analysis/`: selection, robustness, projection, A/B sizing | Done, reproducible |
| `ml-service/`: classifier, calibration, abstention, KB search, similarity, demo seed | Done · 18 tests · ruff clean |
| `triage-service/`: Java 21 / Spring Boot 3.3 core (policy, workflow, approvals + SoD, outbox, KPIs, RBAC) | Done · 211 unit + 26 integration tests · line coverage routing 97.7%, workflow 92.2%, approvals 94.3% (gate 80%) |
| `web/`: React + TypeScript UI (intake, queue, approvals, pilot dashboard, ops) | Done · 20 tests · 86 kB gzip |
| `deploy/`: Dockerfiles, docker-compose, Helm chart, Prometheus/Grafana, Jenkinsfile, GitHub Actions | Done · compose stack healthy (7 services) · `helm lint` clean |
| `contracts/`: shared taxonomy + 12-week simulated seed (3,504 tickets) | Done |
| `docs/`: case answers, architecture, specs, delivery plan, ADRs, decisions log | Done |

Choices the specs left open are recorded in `docs/DECISIONS-LOG.md`.

## Run it
```bash
make test                      # ml-service pytest + triage-service ./mvnw verify + web test/build
make demo                      # ml-service :8000, triage-service (demo profile) :8080, web :5173
docker compose -f deploy/docker-compose.yml up --build   # full stack: PostgreSQL, Kafka, Prometheus, Grafana
make analysis                  # writes analysis/results/analysis.json
make seed                      # regenerates contracts/demo-seed.json
```
Requirements: JDK 21, Node 20+, Python 3.11+; Docker for the compose stack; Helm for `make helm-lint`.

## Demo walk-through (verified end to end, simulated data)
`make demo` (or `make demo ML_PORT=8010 WEB_PORT=5180` if the default ports are busy), then switch personas at the top right.

| # | Persona | What happens | Screenshot |
|---|---|---|---|
| 1 | Ananya (pilot arm) | "VPN won't connect from home since this morning" → *Will go to Network Operations*; on submit, diagnostics find no VPN entitlement and change it to *New VPN access*, awaiting approval from Erik | [routing line](docs/screenshots/01-routing-line.jpg) · [awaiting approval](docs/screenshots/02-awaiting-approval.jpg) |
| 2 | Ananya | "vpn issue" → one question; choosing an option shows that option's fields | [one question](docs/screenshots/03-one-question.jpg) |
| 3 | Ananya | "my laptop is really slow and the fan is loud" → guided fix → *That fixed it* → self-resolved | [guided fix](docs/screenshots/04-guided-fix.jpg) · [done](docs/screenshots/05-self-resolved.jpg) |
| 4 | Lars (comparison arm) | Today's category form only | [control arm](docs/screenshots/06-control-arm.jpg) |
| 5 | Erik (approver) | Inbox with pre-checks → Approve → access provisioned automatically, ticket resolved | [inbox](docs/screenshots/07-approval-inbox.jpg) · [receipt](docs/screenshots/08-approved.jpg) |
| 6 | Rahul (Network agent) | Claim; Re-route stays disabled until a reason is chosen; the re-route writes a `reroute_feedback` row | [re-route](docs/screenshots/09-reroute-needs-reason.jpg) |
| 7 | Yugh (admin) | Treatment vs control with 95% CIs for both categories; Ops kill switch sends Ananya back to LEGACY, and off again | [dashboard](docs/screenshots/10-pilot-dashboard.jpg) · [ops](docs/screenshots/11-ops.jpg) |
| 8 | Ananya | ml-service stopped → the category select appears quietly, the request is still accepted (LEGACY), no error | [fallback](docs/screenshots/12-ml-down-fallback.jpg) · [submitted](docs/screenshots/13-ml-down-submitted.jpg) |

## Docs
`01` data & selection · `02` root-cause discovery · `03` solution design · `04` automation boundary · `05` success measures · `06` risks & fallbacks · `07` architecture · `08` triage-service spec · `09` web UI spec · `10` delivery & operating model · `adr/` decisions

## Note on AI use
Built with Claude (Anthropic). It was used for data analysis code, Monte Carlo modelling, the ML pipeline, design documents and the build specification. The author reviewed every assumption, number and recommendation and can defend them.
