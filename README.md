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

**Projected impact** (Monte Carlo, every assumption named and given a range): VPN **20 h → 8.5 h** (90% interval 7.3–9.7), Laptop **22 h → 11.0 h** (9.7–12.4) with the v1.1 flow levers (size-aware queue order, approvals v2, diagnostics before the question); v1.0 alone projected 10.1 h / 12.4 h. See `docs/11-performance-review.md`. Company-wide mean **17.05 h → 14.2 h** after the pilot, **10.7 h** after wave 2, **8.3 h** after wave 3 (P(< 10 h) > 99%). A two-category pilot can't reach the company-wide < 10 h target alone (41% of all ticket-hours must go). It proves the mechanism that gets there.

**Model** (synthetic history calibrated to the case table): in the pilot categories, **84.6%** of tickets are auto-routed with a **1.6–2.8%** wrong-team rate (point estimate and upper bound), against **32%** misrouting today. 87.8% of pilot-type tickets hidden in "Other / unclear" are caught. Accuracy is 94.6% against a 96.6% ceiling, because the remaining tickets are genuinely ambiguous, and for those the system asks instead of guessing.

## Live demo
**https://zerohop-zeta.vercel.app** (simulated data). A first visit opens the scroll-through tour of how it works (`/tour`), ending in persona cards that open the app as that person; switch personas later at the bottom of the sidebar, or the avatar on a phone. Personas open to work in progress: Ananya has a VPN request waiting for Erik and a fix waiting for her confirmation, and Priya has a question from Rahul to answer (hand-written, excluded from the dashboard).
Hosted on Vercel as one project with three services: the static web app, triage-service and ml-service as containers, with triage reaching ml over a private binding (`vercel.json`). It is stateless by design: in-memory H2 seeded on every cold start, so the demo resets after a few idle minutes and the first request after a pause takes about 20 s (the model answers about 7 s later). The production design (PostgreSQL, Kafka, OIDC, Kubernetes) is in `deploy/` and `docs/07`.

## Architecture
```
web (React/TS) ──► triage-service (Java 21 · Spring Boot 3) ──► ml-service (Python · FastAPI · scikit-learn)
                         │  PostgreSQL (tickets, append-only events, approvals, outbox)
                         └► Kafka (ticket events → ITSM mirror, notifications, analytics)
```
Ericsson-aligned: Java/Spring Boot core, Python for ML, Kubernetes/Helm, Kafka, PostgreSQL, Prometheus/Grafana, Jenkins. Details and design decisions: `docs/07-architecture.md`, `docs/adr/`.

**Measured** (k6, 50 analyze + 10 create requests/s on the compose stack): analyze p99 **35.6 → 20.0 ms** versus v1.0.0, 0 errors. At full case volume (**144,049 tickets**, 12,000 a week for 12 weeks) the seed loads in 23 s, queues and dashboards answer in under 10 ms once cached (the full dashboard takes 0.9 s cold), and the same load test stays inside budget (create p99 76 ms against 300 ms).

## Status (v1.2.0)
| Part | Status |
|---|---|
| `analysis/`: selection, robustness, projection, A/B sizing | Done, reproducible |
| `ml-service/`: classifier, calibration, abstention, KB search, similarity, single-call `/v1/analyze`, demo seed | Done · 22 tests · ruff clean |
| `triage-service/`: Java 21 / Spring Boot 3.3 core (policy, workflow, approvals + SoD, outbox, KPIs, RBAC) | Done · 271 unit + 37 integration tests · line coverage routing 97.7%, workflow 93.1%, approvals 93.9% (gate 80%), 92.0% overall |
| `web/`: React + TypeScript UI, v1.2 "warm glass" design (sidebar shell, intake, queue, approvals, approve-from-link, pilot dashboard, ops) | Done · 86 tests · JS 101 kB gzip (dashboard, ops and the link page load on demand) · Lighthouse accessibility 100 and performance ≥ 93 on Get help, Queue and Dashboard, desktop and mobile |
| `deploy/`: Dockerfiles, docker-compose, Helm chart, Prometheus/Grafana, Jenkinsfile, GitHub Actions, k6 load test | Done · compose stack healthy (7 services) · `helm lint` clean · k6 inside budget at demo and full volume |
| `contracts/`: shared taxonomy + 12-week simulated seed (3,504 tickets; `--sample 1.0` generates the full 144k) | Done |
| `docs/`: case answers, architecture, specs, delivery plan, ADRs, decisions log | Done |

Choices the specs left open are recorded in `docs/DECISIONS-LOG.md`.

## Run it
```bash
make test                      # ml-service pytest + triage-service ./mvnw verify + web test/build
make demo                      # local: ml-service :8000, triage-service (demo profile) :8080, web :5173
docker compose -f deploy/docker-compose.yml up --build   # full stack: PostgreSQL, Kafka, Prometheus, Grafana
make analysis                  # writes analysis/results/analysis.json
make seed                      # regenerates contracts/demo-seed.json
```
Requirements: JDK 21, Node 20+, Python 3.11+; Docker for the compose stack; Helm for `make helm-lint`.

## Demo walk-through (verified end to end, simulated data)
`make demo` (or `make demo ML_PORT=8010 WEB_PORT=5180` if the default ports are busy), then switch personas at the top right.

| # | Persona | What happens | Screenshot |
|---|---|---|---|
| 1 | Ananya (pilot arm) | "VPN won't connect from home since this morning" → before she sends, diagnostics find no VPN entitlement: *Will go to Identity & Access · New VPN access*, with the access fields and Erik named as approver | [routing line](docs/screenshots/v1.2/get-help-1440.jpg) · [phone](docs/screenshots/v1.2/get-help-390.jpg) · [My requests](docs/screenshots/v1.2/my-requests-1440.jpg) · [request drawer](docs/screenshots/v1.2/my-requests-drawer-1024.jpg) |
| 2 | Priya (pilot arm, has VPN) | "vpn issue" → one question, already narrowed to two options (her entitlement rules out "new access") | [narrowed question](docs/screenshots/v1.2/get-help-question-1440.jpg) · [phone](docs/screenshots/v1.2/get-help-question-390.jpg) |
| 2b | Ananya | "vpn issue" → no question at all: her account already answers it, so it goes straight to an access request | [decided by diagnostics](docs/screenshots/14-decided-by-diagnostics.jpg) |
| 3 | Ananya | "my laptop is really slow and the fan is loud" → guided fix plus her laptop's findings (21 days without restart, 3 pending updates) → *That fixed it* → self-resolved | [guided fix](docs/screenshots/v1.2/get-help-fix-1440.jpg) · [done (v1.1)](docs/screenshots/05-self-resolved.jpg) |
| 4 | Lars (comparison arm) | Today's category form only | [control arm](docs/screenshots/v1.2/get-help-control-1440.jpg) |
| 5 | Erik (approver) | Ananya's request is at the top of his notification feed (as sent to Teams / e-mail) → Approve from the notification with a signed single-use token, no sign-in → access provisioned, ticket resolved | [approvals](docs/screenshots/v1.2/approvals-1440.jpg) · [link on a phone](docs/screenshots/v1.2/approve-from-link-390.jpg) · [confirm sheet](docs/screenshots/v1.2/approve-from-link-sheet-390.jpg) |
| 6 | Rahul (Network agent) | *Take next* claims the top of the size-aware queue (smallest job first, anything over 8 h goes first); Re-route stays disabled until a reason is chosen | [queue](docs/screenshots/v1.2/queue-1440.jpg) · [tablet drawer](docs/screenshots/v1.2/queue-drawer-1024.jpg) · [re-route (v1.1)](docs/screenshots/09-reroute-needs-reason.jpg) |
| 7 | Yugh (admin) | Treatment vs control with 95% CIs for both categories; drift against training and against weeks 1–2, both under 0.2; Ops kill switch sends Ananya back to LEGACY, and off again | [dashboard](docs/screenshots/v1.2/dashboard-1440.jpg) · [phone](docs/screenshots/v1.2/dashboard-390.jpg) · [ops](docs/screenshots/v1.2/ops-1440.jpg) · [kill-switch dialog](docs/screenshots/v1.2/ops-kill-switch-dialog-1440.jpg) |
| 8 | Ananya | ml-service stopped → the category select appears quietly, the request is still accepted (LEGACY), no error | [fallback](docs/screenshots/12-ml-down-fallback.jpg) · [submitted](docs/screenshots/13-ml-down-submitted.jpg) |

On the demo seed the dashboard reads: misrouting 32.7% → 1.5%, repeat contacts 21.0% → 6.9%, zero-hand-off 98.4%, CSAT +0.89, all *On target*. Mean resolution 22.4 h → 11.5 h; per category VPN 10.2 h (target ≤ 11 h, on target) and Laptop **13.0 h** (target ≤ 13 h, *Not yet* by 0.03 h). The seed simulates the v1.0 mechanics only; the v1.1 flow levers are in the projection, not in the seed.

## Screens (v1.2 "warm glass")
Every screen at 1440, 1024 and 390 px is in [`docs/screenshots/v1.2/`](docs/screenshots/v1.2/); the approved mockups are in [`docs/design/mockups.pdf`](docs/design/mockups.pdf).

| Get help | Queue | Dashboard |
|---|---|---|
| ![Get help](docs/screenshots/v1.2/get-help-1440.jpg) | ![Queue](docs/screenshots/v1.2/queue-1440.jpg) | ![Dashboard](docs/screenshots/v1.2/dashboard-1440.jpg) |
| **Approvals** | **Approve from a notification (phone)** | **Ops** |
| ![Approvals](docs/screenshots/v1.2/approvals-1440.jpg) | ![Approve from link](docs/screenshots/v1.2/approve-from-link-sheet-390.jpg) | ![Ops](docs/screenshots/v1.2/ops-1440.jpg) |

## Docs
`01` data & selection · `02` root-cause discovery · `03` solution design · `04` automation boundary · `05` success measures · `06` risks & fallbacks · `07` architecture · `08` triage-service spec · `09` web UI spec · `10` delivery & operating model · `11` performance review (v1.1: projection, latency, full-volume test) · `adr/` decisions

## Note on AI use
Built with Claude (Anthropic). It was used for data analysis code, Monte Carlo modelling, the ML pipeline, design documents and the build specification. The author reviewed every assumption, number and recommendation and can defend them.
