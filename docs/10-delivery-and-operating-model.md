# 10 · Delivery plan and operating model (3 people, 3 months)

## 1. Team (the case's three people)
| Role | Owns | Typical week |
|---|---|---|
| **Pilot lead / service-desk process owner** | Discovery interviews, taxonomy and reason codes, guided-fix content with resolver teams, approver onboarding, change management, steering updates, go/no-go | 40% process & content, 30% stakeholders, 30% reviewing disputed tickets |
| **Automation / ML engineer** | triage-service + ml-service, integrations (directory, endpoint, provisioning, ITSM), deployment, retraining pipeline | 70% build, 30% operate |
| **Analyst / QA** | Data extraction and labelling, process mining, KPI definitions and dashboard, A/B analysis, shadow-mode scoring, test plans | 50% analysis, 30% testing, 20% labelling |

**RACI (main decisions):** model promotion: Engineer R, Lead A, Analyst C · mode changes: Lead A/R · approval policy: IAM owner A, Lead R · KPI sign-off: Analyst R, steering A.

## 2. Timeline
| Weeks | Phase | Exit criteria |
|---|---|---|
| 1–2 | **Discovery** (doc 02): baseline re-measured, hand-off graph, time decomposition, root-cause Pareto, labelled set, integration spike | Assumptions A1–A7 measured; **go/no-go** |
| 3–4 | **Build + SHADOW**: intake, routing, approvals, diagnostics; model trained on real history; predictions logged against real outcomes | Shadow precision at threshold ≥ 95% (Wilson LB) on 2 weeks of live tickets |
| 5–6 | **ASSIST**: triage agents confirm suggestions; guided fixes live; approvers on one-click flow | Agent agreement ≥ 90%; no Sev-1 incidents; approvers onboarded |
| 7–12 | **AUTO + A/B (50/50 by employee)**: weekly retrain with promotion gate; weekly KPI review | Doc 05 decision rule at week 12 |
| 12 | **Decision** | Scale / extend / stop |

## 3. Weekly operating rhythm
- **Mon:** KPI review (dashboard) with resolver team leads: misroutes with reasons, disputed tickets, approval P90.
- **Wed:** model retrain → promotion gate → deploy (or hold), with the report attached.
- **Fri:** guided-fix content review (funnel: shown → clicked → fixed), per article.
- **Daily (15 min):** triage queue and alerts (precision proxy, PSI, outbox lag, ml fallback).

## 4. Scale-out plan (after a "scale" decision)
| Wave | Adds | Reuses | Expected company-wide mean (P50) |
|---|---|---|---|
| 1 (pilot) | VPN access, Laptop performance | — | 14.2 h |
| 2 (months 4–6) | Software installation, Travel expense, Finance system access | Approval flow (VPN) for Software/Finance; guided fixes for Travel | 10.7 h |
| 3 (months 7–9) | Password reset (self-service reset), Email, rest of "Other" | Full taxonomy; classifier already predicts all intents in shadow | 8.3 h (P(< 10 h) > 99%) |

## 5. Engineering principles applied
- **Single source of truth:** `contracts/taxonomy.json` is shared by Java and Python; the seed and analysis read the same table.
- **Pure core, ports at the edge:** `DecisionPolicy` is a pure function; directory, endpoint, provisioning and ITSM sit behind interfaces with simulated adapters.
- **Safe by default:** kill switch, modes, server-side re-evaluation of every decision, SoD in code, idempotency keys, optimistic locking, transactional outbox.
- **Measure everything from events:** KPIs recompute from the append-only event table.
- **Test the policy, not just the code:** parameterised tests for every decision branch; model promotion gate; A/B for the business claim.
- **Right-sized:** two services, one database, Kafka only for integration. Sized for 100× peak; we scale people processes (approvals) before infrastructure.
