# ZeroHop

**Route every employee support request to the right team the first time.**

ZeroHop is a pilot design and a working prototype for a central employee support desk. Today employees pick a
category from a list, and a quarter of tickets reach the wrong team first. ZeroHop reads what the request is
*about*, asks one plain question when it is not sure, attaches diagnostics, offers a guided fix when one exists,
and automates everything around privileged approvals while the approval itself stays with a person.

**Live demo:** https://zerohop-zeta.vercel.app (simulated data; the first load after a pause takes about 20 s)

| Get help | Queue | Pilot dashboard |
|---|---|---|
| ![Get help](docs/screenshots/v1.2/get-help-1440.jpg) | ![Queue](docs/screenshots/v1.2/queue-1440.jpg) | ![Dashboard](docs/screenshots/v1.2/dashboard-1440.jpg) |

## The case it answers

Case Study 1 (Ericsson): an employee support desk receives about 12,000 tickets a week, takes 18 h on average to
resolve them, and must get below 10 h. Requests are routed by the category the employee picks, which causes
hand-offs, slow resolution and repeat contacts. The case asks for a three-month pilot run by three people:

| Task | Our answer | Detail |
|---|---|---|
| 1. Which two categories to pilot | **VPN access and Laptop performance**: 25% of tickets but 31% of ticket hours, and the pair ranks first under 92% of 20,000 random weightings of the criteria | `docs/01` |
| 2. How to find the causes | Two weeks of discovery: rebuild ticket journeys, split time by stage, compare the picked category with the final team, label 400 misroutes, then go / no-go | `docs/02` |
| 3. End-to-end approach | Free-text intake, a calibrated model that routes alone only when sure (otherwise it asks one question), guided fixes, diagnostics, pre-checked approvals, confirm-to-close | `docs/03` |
| 4. What to automate | Automate only what can be undone, is measured and is not an access decision; separation of duties is enforced in code | `docs/04` |
| 5. Success measures | Six measures with committed, likely and best-realistic values, judged by an A/B test randomised by employee | `docs/05` |
| 6. Risks and fallbacks | Early signals, a fallback for each, and one switch that returns all routing to today's process | `docs/06` |

**Expected result (simulated, every assumption stated as a range):** pilot resolution time VPN 20 h → 8.5 h and
Laptop 22 h → 11.0 h; tickets sent to the wrong team 32% · 24% → about 6%. Two categories cannot reach the
company-wide target alone, so if the second wave of categories follows, the company average is projected under
10 h by month six (likely 8.8 h).

The submitted deck, report and calculations workbook are in [`submission/final/`](submission/final/).

## How it works

```
web (React, TypeScript) ──► triage-service (Java 21, Spring Boot 3) ──► ml-service (Python, FastAPI, scikit-learn)
                                  │  PostgreSQL: tickets, append-only events, approvals, outbox
                                  └► Kafka: ticket events to the ITSM mirror, notifications, analytics
```

- **triage-service** decides: it re-runs the routing policy on the server, runs the ticket workflow and the
  approvals, and falls back to today's routing if the model is slow or down.
- **ml-service** suggests: request type, confidence, knowledge-base fixes and similar tickets.
- **web** is the employee, support analyst, approver and pilot-dashboard interface.
- One taxonomy file, [`contracts/taxonomy.json`](contracts/taxonomy.json), defines categories, request types and
  teams for all three services.

Architecture and design decisions: [`docs/07-architecture.md`](docs/07-architecture.md) and [`docs/adr/`](docs/adr/).

## Run it

Requirements: JDK 21, Node 20+, Python 3.11+. Docker for the full stack, Helm for `make helm-lint`.

```bash
make test        # ml-service pytest, triage-service ./mvnw verify, web tests and build
make demo        # ml-service :8000, triage-service (demo profile) :8080, web http://localhost:5173
docker compose -f deploy/docker-compose.yml up --build   # full stack with PostgreSQL, Kafka, Prometheus, Grafana
make analysis    # re-runs the case-table analysis into analysis/results/
make seed        # regenerates the 12-week simulated demo data
```

If the default ports are busy: `make demo ML_PORT=8010 WEB_PORT=5180`. In the app, switch between the demo
personas (employee, support analyst, approver, admin) at the bottom of the sidebar.

Offline (no internet, e.g. presenting from a laptop):

```bash
./scripts/run_local_demo.sh --prepare   # once, with internet: installs, trains the model, builds the service
./scripts/run_local_demo.sh --reset     # offline: fresh seeded demo data, then UI at http://localhost:5173
./scripts/run_local_demo.sh             # offline: keeps the current demo data
```

It never calls the network at run time and drops H2's `AUTO_SERVER` mode, which needs a network address.
It was tested with all non-localhost traffic blocked.

## Repository

| Path | What |
|---|---|
| `analysis/` | Case-table analysis: pilot selection, Monte Carlo projection, A/B sample sizes, lever split |
| `contracts/` | Shared taxonomy and the simulated demo seed |
| `ml-service/` | Classifier with calibration and abstention, knowledge-base search, similarity |
| `triage-service/` | Core service: routing policy, workflow, approvals, outbox, KPIs |
| `web/` | React and TypeScript interface |
| `deploy/` | Dockerfiles, docker-compose, Helm chart, Prometheus, Jenkins, GitHub Actions, k6 load tests |
| `docs/` | Case answers (01–06), architecture and specs (07–09), delivery plan (10), performance review (11), ADRs, decisions log |
| `submission/final/` | The submitted deck, report and workbook |
| `scripts/` | Demo launcher and the scripts that build and cross-check the submission files |

All ticket data in this repository is simulated from the case's summary table; no real employee data is used.

## Note on AI use

Built with Claude (Anthropic) as an assistant for analysis code, modelling, the ML pipeline, documents and the
prototype. The problem framing, assumptions, choices and recommendations are the author's, and every number was
checked against the case table and the workbook.

## License

[MIT](LICENSE) © 2026 Yugh Juneja
