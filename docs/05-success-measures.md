# 05 · How we know if the pilot worked (case task 5)

Six measures: three primary (one per business objective), one guardrail, and two supporting drivers. All are computed from `tickets` and the append-only `ticket_events` table, so definitions can be recomputed over history if they change. All are reported **by arm (control vs treatment)** and by pilot category, weekly.

| # | Measure | Exact definition | Baseline | Pilot target (treatment, by week 12) | Objective |
|---|---|---|---|---|---|
| **M1** | **Mean resolution time** (also P50, P90) | `resolved_at − created_at` for tickets resolved in the week, including self-resolved | VPN 20 h, Laptop 22 h (re-measured week 1) | **VPN ≤ 11 h, Laptop ≤ 13 h**; treatment ≥ 35% lower than control, significant at p < 0.05 | Resolution time |
| **M2** | **Incorrect-routing rate** | share of tickets with ≥ 1 `rerouted` event before resolution | VPN 32%, Laptop 24% | **≤ 10%** each | Routing |
| **M3** | **Repeat-contact rate** | (reopened tickets + follow-up contacts merged as duplicates + new ticket by same employee, same intent within 7 days) ÷ tickets | VPN 18%, Laptop 21% | **≤ 10%** | Experience |
| **M4** | **Unresolved guardrail** | open tickets older than 48 h (count and share) **and** reopen rate | measured week 1 | **Not worse than control** (non-inferiority margin +2 pts) | "without increasing unresolved tickets" |
| **M5** | **Zero-hand-off resolution rate** | share resolved by guided fix or by the first team routed to, with no re-route | measured week 1 | **≥ 75%** (self-resolved ≥ 20%) | Driver of M1/M2 |
| **M6** | **Employee satisfaction (CSAT)** | 1–5 rating at confirm-to-close (one tap) | measured weeks 1–4 | **+0.5 vs control** | Experience |

**Operational health (watched, not success criteria):** auto-route coverage and precision proxy (auto-routed and not re-routed), ask rate, triage rate, approval cycle time (P50/P90), drift PSI, ml-service p99 latency and fallback rate.

## Measurement design
- **Randomisation unit = employee** (`SHA-256(salt + employeeId) mod 10000 < 5000` → treatment). Each employee always gets the same experience, which avoids contamination from someone using both flows.
- **Sample size:** to detect a 20% change in mean resolution (CV ≈ 1) at α = 5%, power 80%, we need ~393 resolved tickets per arm per category. At 1,600 and 1,400 tickets a week split 50/50, that is **< 1 week**. Halving the misroute rate needs 111 (VPN) / 160 (Laptop) per arm. We run 6 A/B weeks so we can also see weekly trends and novelty effects.
- **Analysis:** Welch t-test on log-hours plus a bootstrap CI on the mean difference; two-proportion z-test for M2/M3; non-inferiority test for M4. Dashboard shows effect ± 95% CI, not just point estimates.
- **Right-censoring:** tickets still open at the cut-off are excluded from M1 but counted in M4, so slow tickets can't make M1 look better without M4 showing it.

## Decision rule at week 12
- **Scale (go to wave 2):** M1 and M2 hit target in both categories, M4 non-inferior, M6 not worse.
- **Extend 4 weeks:** M1 or M2 improved significantly but below target. Use the time decomposition (doc 02, step 2) to find the stuck component.
- **Stop / rethink:** no significant M1 improvement, or M4 is worse. See doc 06, section 3.
