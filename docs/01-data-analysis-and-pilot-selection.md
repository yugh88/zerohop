# 01 · Data analysis and pilot selection (case task 1)

All numbers are reproducible: `python -m analysis.pilot_selection` → `analysis/results/analysis.json`.

## 1. What the table says

| Request type | Vol/wk | Misroutes/wk | Share of all misroutes | Ticket-hours/wk | Share of hours | Hours above 10 h target | Repeat contacts/wk | Privileged |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Password reset | 2,200 | 176 | 6.0% | 11,000 | 5.4% | 0 | 132 | No |
| **VPN access** | 1,600 | **512** | **17.5%** | **32,000** | **15.6%** | **16,000** | 288 | Yes |
| **Laptop performance** | 1,400 | 336 | 11.5% | 30,800 | 15.1% | **16,800** | **294** | No |
| Software installation | 1,200 | 336 | 11.5% | 21,600 | 10.6% | 9,600 | 168 | Yes |
| Travel expense | 1,800 | 324 | 11.1% | 28,800 | 14.1% | 10,800 | 216 | No |
| Finance system access | 600 | 210 | 7.2% | 18,000 | 8.8% | 12,000 | 120 | Yes |
| Email issue | 1,300 | 156 | 5.3% | 13,000 | 6.4% | 0 | 117 | No |
| Other / unclear | 1,900 | 874 | 29.9% | 49,400 | 24.1% | 30,400 | 532 | Depends |
| **Total** | **12,000** | **2,924 (24.4%)** | | **204,600** | | **95,600** | **1,867 (15.6%)** | |

Ticket-hours = volume × average resolution. Misroutes = volume × incorrect-routing %.

### Insights

1. **The stated 18 h baseline doesn't match the table.** The volume-weighted mean of the table is **17.05 h**. The 0.95 h gap is probably reopened or repeat-contact time, or a different averaging window. We use the table for relative comparisons and **re-measure the true baseline in pilot week 1** (assumption A1).
2. **The target is very large.** Getting below 10 h means removing **84,600 of 204,600 ticket-hours a week (41%)**. No two categories can do that alone, because the biggest single category holds only 24% of the hours. A two-category pilot cannot hit the company-wide target by itself. **Its job is to prove the mechanism** that then scales to reach it (section 5). We say this openly instead of promising 10 h from the pilot.
3. **Misrouting moves with slowness and with repeat contacts.** Across the 8 types, correlation(misroute %, resolution h) = **0.89** and correlation(misroute %, repeat %) = **0.93**. A regression gives roughly +0.57 h of average resolution per point of misrouting. With only 8 points and obvious confounding (complex types are both misrouted more and slower), this is a **direction, not a causal estimate**. Discovery (doc 02) measures the real hand-off penalty from assignment history.
4. **"Other / unclear" is the biggest pool of pain** (30% of misroutes, 24% of hours, 28% of repeats). But it is not a category: it is a mix of every type, filed when the employee could not pick. Treating it as one of the two pilot categories would mean building the full taxonomy, which is out of reach for 3 people in 3 months. **The right move is to define the pilot scope by the ticket's real intent, read from its text.** Then the pilot types hiding inside "Other" are pulled in automatically (≈30% of "Other" by volume, ~560 tickets/week if the mix is proportional; assumption A6).
5. **Password reset and Email are already under 10 h** with low misrouting. Little to gain from routing. (Self-service password reset is a cheap wave-3 win.)
6. **Finance system access** has the worst rates (35%, 30 h) but small volume (600/wk). It is also privileged *and* financially regulated. Too much audit and control risk for a first pilot. It is a wave-2 candidate once the approval pattern is proven on VPN.

## 2. Selection method

Each category gets a score from four criteria that map directly to the business objectives:

| Criterion | Objective it serves | Weight (default) |
|---|---|---:|
| Misroutes per week | Reduce incorrect routing | 0.30 |
| Hours above the 10 h target | Reduce resolution time | 0.30 |
| Repeat contacts per week | Employee experience | 0.20 |
| Pilot feasibility (3 people, 3 months) | Practical for a first pilot | 0.20 |

Impact criteria are min-max normalised across the 8 types, then **multiplied by feasibility**, so a category that cannot be piloted cannot win on size alone. Feasibility is the only judgement input, and it is written down:

| Type | Feasibility | Why |
|---|---:|---|
| Password reset, Laptop, Email | 1.0 | Well-defined, non-privileged, reversible actions |
| VPN access, Software installation | 0.8 | Privileged: approval stays human; automation works around it |
| Travel expense | 0.7 | Owned by Finance; the pilot team can't change its policy or approvals |
| Finance system access | 0.5 | Privileged **and** regulated; low volume, audit-heavy |
| Other / unclear | 0.2 | Not a category; would need the whole taxonomy |

## 3. Result

| Rank | Pair | Score |
|---:|---|---:|
| **1** | **VPN access + Laptop performance** | **1.00** |
| 2 | Laptop performance + Software installation | 0.84 |
| 3 | Laptop performance + Travel expense | 0.82 |
| 4 | VPN access + Software installation | 0.79 |

**Robustness:** we re-ran the ranking 20,000 times with random weights (Dirichlet) and every feasibility value jittered by ±0.15. **VPN + Laptop ranks first in 91.9% of runs and in the top three in 97.3%.** The choice doesn't depend on our weights.

## 4. Why VPN access + Laptop performance (the argument, not just the score)

- **Largest concrete pain:** together 25% of volume, **31% of all ticket-hours, 29% of misroutes, 31% of repeat contacts** and **32,800 hours a week above target**. Each is the top concrete category on at least one objective.
- **Same root cause, made visible:** each employee-facing category maps to *several* resolver teams. "VPN access" holds new-access requests (Identity & Access, privileged), connection faults (Network Ops) and MFA problems. "Laptop performance" holds slowness (End-User Computing), hardware faults (Hardware Services) and full disks. Routing the whole category to one default team misroutes every ticket of the other intents *by construction*. Routing on intent fixes this. It is the cleanest test of the core hypothesis.
- **One privileged and one non-privileged category:** the pilot proves both patterns that every later wave reuses: (a) automating *around* a mandatory human approval (VPN new access), and (b) zero-touch guided fixes with attached diagnostics (laptop, VPN connectivity).
- **Owned by IT:** the 3-person pilot team can change the intake, routing and runbooks without negotiating another function's policy.
- **Easy to measure quickly:** 3,000 tickets a week means a 50/50 A/B test detects a 20% change in resolution time with ~393 tickets per arm per category. **That's under one week of data** (power 80%, α = 5%, CV = 1). The pilot can show real evidence by week 6.

**Why not the obvious alternatives**
- *Other / unclear:* biggest pool but not piloteable as a category. We capture the pilot-type part of it anyway through intent-based scope (insight 4).
- *Software installation:* same approval pattern as VPN but less pain on every axis (336 misroutes, 9,600 h above target, 168 repeats). It reuses VPN's approval flow in wave 2 at little extra cost.
- *Travel expense:* similar hours, but owned by Finance and with lower routing pain. Wave 2.
- *Finance system access:* highest rates, small volume, regulated. Wave 2, after the approval pattern is proven.

## 5. What the pilot is expected to achieve (Monte Carlo, 20,000 runs)

Each assumption is named, given a range and propagated. They are validated in discovery (doc 02).

| | Baseline | Projected P50 (P10–P90) |
|---|---:|---:|
| VPN access, resolution | 20 h | **10.1 h (8.8–11.4)** |
| Laptop performance, resolution | 22 h | **12.4 h (10.9–13.9)** |
| VPN access, misrouting | 32% | 12% (9–15%) conservative; model evidence suggests < 5% |
| Laptop, misrouting | 24% | 9% (7–11%) |
| **Company-wide mean**, after pilot (wave 1) | 17.05 h | **14.2 h** |
| after wave 2 (+ Software, Travel, Finance access) | | **10.7 h** (P(< 10 h) = 8%) |
| after wave 3 (+ Password, Email, rest of Other) | | **8.3 h** (P(< 10 h) > 99%) |
| Company-wide misrouting after waves 1 / 2 / 3 | 24.4% | 18.9% / 13.0% / 8.2% |

**Most sensitive assumptions** (pilot-scope mean, one at a time): info-completeness gain from structured intake and diagnostics (swing 2.1 h), laptop zero-touch share (1.4 h), VPN zero-touch share (0.9 h), approval-wait cut (0.7 h). So discovery measures these first, and the pilot dashboard tracks each one as its own metric.

### Assumptions register

| # | Assumption | Range | How it is validated |
|---|---|---|---|
| A1 | True baseline mean (table 17.05 h vs stated 18 h) | — | Recompute from ticket timestamps, week 1 |
| A2 | Extra hours per misroute (hand-off penalty) | 6–14 h | Assignment history: time in wrong queue + re-triage |
| A3 | Relative misroute reduction | 50–75% | Offline classifier eval on real history (week 2); shadow mode (weeks 3–4) |
| A4 | Zero-touch share: VPN 12–25%, Laptop 20–40% | | Sample 300 resolved tickets per category: was the fix scriptable? |
| A5 | Approval wait = 35–55% of privileged time; cut by 40–70% | | Approval timestamps in history |
| A6 | Share of "Other" whose real type is VPN/Laptop ≈ volume share; 50–80% captured | | Classify historical "Other" tickets, check against final resolving team |
| A7 | Info-completeness gain 10–25% | | Count "requested info from employee" loops in history |
