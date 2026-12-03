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
| 6. Risks and fallbacks | A sensitivity ranking of every assumption, week-2 / 6 / 12 tripwires with carry-on and change-plan numbers, a fallback for each risk, and one switch that returns all routing to today's process | `docs/06` |

**Expected result (simulated, every assumption stated as a range):** pilot resolution time VPN 20 h → 8.8 h and
Laptop 22 h → 13.0 h; tickets sent to the wrong team 32% · 24% → about 6%. Two categories cannot reach the
company-wide target alone: with VPN and laptop at zero hours the average would still be 12.8 h. The commitment is a
rule set by one measure. Week 2: measured offline on past Other tickets; weeks 3–4: confirmed in the silent trial;
week 6: if ≥ 50% routed right, plan D (under 10 h by month 6, 92.3% of simulations), else plan C (month 9, 92.3%).
Plan C's month 6 is likely 9.7 h, under 10 h in only 67.5%, after v1.3 anchored the self-fix and queue assumptions in
a published benchmark and real data.

## Evidence: real data first

| What | Data (licence) | Result | Script |
|---|---|---|---|
| Routing on pilot-type tickets | Kaggle "IT Service Ticket Classification" (CC0), 742 VPN / laptop-type of 47,837 | 88.9% right; 73.0% routed alone, 97.4% of those right | `ml-service/zerohop_ml/ml/real_evidence.py` |
| Model vs keyword rules (same coverage) | Kaggle (CC0) · Zenodo 7648117 (CC BY 4.0), 2,229 tickets | 19.7 points fewer wrong-team tickets · only 0.8 on the second company | same |
| A second company, out of domain | train Kaggle, test Zenodo, the 3 topics both share | 79.8% vs 92.5% trained there; 81.1% right when routed alone (v1.3's 75.1% let the model predict labels Zenodo never uses) | `experiments/bakeoff/` |
| Bigger models (rule set before testing) | same data | none adopted: DeBERTa +2.2 and an average +2.1 points on a new company, within the noise; Mistral 7B (local) +11 points but 0.8 s a ticket and routes none alone | `experiments/bakeoff/BAKEOFF.md` |
| How many own tickets | learning curve, same data | 5,000 to come within 2 points of training on that company; Ericsson's existing history holds them, so the model trains on them in week 2 | same |
| Hand-offs and waiting | UCI ServiceNow incident log (CC BY 4.0), 24,918 incidents | +59 h per reassignment (association); 26% of open hours not yet picked up | `analysis/handoff_evidence.py` |
| Self-fix share | MetricNet via HDI (2018), cited | 8.9% average self-service completion, best 48% | ranges in `analysis/pilot_selection.py` |
| Sensitivity | the assumption ranges | top 3 for month 6: complete fields, "Other" caught, queue share | `analysis/tornado_month6.py` |

Synthetic tickets (`ml-service/zerohop_ml/ml/synth.py`) are used only for volume and stress testing. Filters, keyword-rule
settings and the cross-dataset label mapping are in `ml-service/zerohop_ml/ml/evidence_config.json`; 20 random matched
tickets are in `ml-service/results/pilot_filter_sample.md`. The BPI Challenge 2013/2014 logs were not used (non-commercial terms).

**The submission is one self-contained deck** (the brief allows a PowerPoint or a Word document):
[`submission/deck_v1.5/ZeroHop_CaseStudy1_Deck_v1.5.1.pptx`](submission/deck_v1.5/) — cover, six main slides and two
appendix slides. Appendix A holds every formula needed to recompute the headline numbers by hand and the full
assumption table; Appendix B holds what was tested, the learning curve, the data sources with licences, what we need
from Ericsson and the generative-AI note. The v1.4.3 report and calculations workbook (with PDF copies) stay in
[`submission/final/`](submission/final/) as backing material for the in-person round; the deck's numbers match them
(`scripts/submission/check_submission.py`, 0 mismatches).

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
| `submission/deck_v1.5/` | The submission: one self-contained deck |
| `submission/final/` | Backing report and workbook (v1.4.3), with PDF copies |
| `scripts/` | Demo launcher and the scripts that build and cross-check the submission files |

All ticket data in this repository is simulated from the case's summary table; no real employee data is used.

## Note on AI use

Built with Claude (Anthropic) as an assistant for analysis code, modelling, the ML pipeline, documents and the
prototype. The problem framing, assumptions, choices and recommendations are the author's, and every number was
checked against the case table and the workbook.

## License

[MIT](LICENSE) © 2026 Yugh Juneja
