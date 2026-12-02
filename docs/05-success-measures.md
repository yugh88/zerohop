# 05 · How we know if the pilot worked (case task 5)

Six measures: three primary (one per business objective), one guardrail, and two employee-experience measures. All are computed from `tickets` and the append-only `ticket_events` table, so definitions can be recomputed over history if they change. All are reported **by arm (control vs treatment)** and by pilot category, weekly.

Every measure has three tiers (computed by `analysis/kpi_tiers.py` from `analysis/plan_18h.py` and `ml-service/results/real_eval.json`; every value is in the workbook's KPI_Tiers sheet):
- **Committed**: what we promise. It holds in about 90% of simulations or under every evidence case; for M4 it is the stop rule and for M6 the stated target.
- **Expected**: the Monte Carlo P50, or the midpoint of the real-data evidence.
- **Stretch**: the P10 (P90 where higher is better) or the best realistic evidence case. Never presented as a promise.

| # | Measure | Exact definition | Today | Committed | Expected | Stretch |
|---|---|---|---|---|---|---|
| **M1** | **Mean resolution time** (also P50, P90) | `resolved_at − created_at` for tickets resolved in the week, including self-resolved | VPN 20 h · Laptop 22 h (re-measured week 1) | ≤ 11 h · ≤ 15 h (beyond the P90) | 8.8 h · 13.0 h | 7.5 h · 11.7 h |
| **M2** | **Incorrect-routing rate** | share of tickets with ≥ 1 `rerouted` event before resolution | 32% · 24% | ≤ 12% · ≤ 9%; scale-up floor: at least halved | 6.1% (real data: 69.1% auto × 3.7% wrong + 30.9% human × 11.5%) | 5.0% (real data, people at 8%) |
| **M3** | **Repeat contacts · clarifying questions** | (reopened + merged duplicates + same employee, same intent within 7 days) ÷ tickets; questions asked per ticket | 18% · 21% | ≤ 10% · ≤ 1 question (product rule) | 5.4% · 8.0% (repeats follow misrouting, r = 0.93) | 3.9% · 5.9% |
| **M4** | **Unresolved guardrail** | open tickets older than 48 h (count and share) **and** reopen rate | ≈ 8.7% open > 48 h (model; measured week 1) | Not worse than control (non-inferiority margin +2 pts; stop rule) | −84% open > 48 h | −91% |
| **M5** | **First useful response · fixed with no agent** | time to the first agent action that is not a reassignment, or a guided fix; share closed with no agent touch | ≈ 10.5 h (model; measured week 1) | −30% · ≥ 12% (met in 93% of simulations) | −45% · 17.0% | −51% · 21.5% |
| **M6** | **Employee satisfaction (CSAT)** | 1–5 rating at confirm-to-close (one tap) | measured weeks 1–4 | +0.5 vs control (≈ 5× the minimum detectable effect of 0.09) | not modelled | — |

Methods: M4 assumes lognormal resolution times with the same CV (0.8–1.5) before and after, with means from the Monte Carlo. M5's first useful response is the queue wait plus, for misroutes, the hand-off penalty; queue order, fewer misroutes and self-fixes cut it. M6 has no honest model, so it has no expected value.

**Operational health (watched, not success criteria):** auto-route coverage and precision proxy (auto-routed and not re-routed), ask rate, triage rate, approval cycle time (P50/P90), drift PSI, ml-service p99 latency and fallback rate.

## Measurement design
- **Randomisation unit = employee** (`SHA-256(salt + employeeId) mod 10000 < 5000` → treatment). Each employee always gets the same experience, which avoids contamination from someone using both flows.
- **Sample size:** to detect a 20% change in mean resolution (CV ≈ 1) at α = 5%, power 80%, we need ~393 resolved tickets per arm per category. At 1,600 and 1,400 tickets a week split 50/50, that is **< 1 week**. Halving the misroute rate needs 111 (VPN) / 160 (Laptop) per arm. We run 6 A/B weeks so we can also see weekly trends and novelty effects.
- **Analysis:** Welch t-test on log-hours plus a bootstrap CI on the mean difference; two-proportion z-test for M2/M3; non-inferiority test for M4. Dashboard shows effect ± 95% CI, not just point estimates.
- **Right-censoring:** tickets still open at the cut-off are excluded from M1 but counted in M4, so slow tickets can't make M1 look better without M4 showing it.

## Decision rule at week 12
- **Scale (go to wave 2):** M1 and M2 meet the committed tier in both categories, M4 non-inferior, M6 not worse.
- **Extend 4 weeks:** M1 or M2 improved significantly but short of the committed tier. Use the time decomposition (doc 02, step 2) to find the stuck component.
- **Stop / rethink:** no significant M1 improvement, or M4 is worse. See doc 06, section 3.
