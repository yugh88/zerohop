# 11 · Post-build performance review (v1.1)

Question asked: where can ZeroHop get faster or more efficient — in the **business outcome** the case measures
(resolution time, misrouting, repeat contacts) and in **system latency**? Everything below was measured or
simulated; scripts are named so each number can be re-run.

## 1. Headline
- **Routing is close to its ceiling.** Accuracy 94.6% vs a 96.6% Bayes ceiling for this data. We tested
  routing on team-level probability (summing intents that share a team) and it adds **0** auto-routed tickets:
  the remaining uncertain tickets sit between *different* teams. On an independent 6,000-ticket sample the
  wrong-team rate of auto-routed pilot tickets is **2.8%** (1.6% on the training report's test split): both
  inside the 5% budget, but quote the range, not the best number.
- **So the next hours come from the flow, not the model.** Ranked by the sensitivity analysis (doc 01, section 5):
  complete-first-time intake and diagnostics (2.1 h swing), laptop zero-touch share (1.4 h), VPN zero-touch
  share (0.9 h), approval wait (0.7 h), misroute reduction (0.7 h). One lever wasn't modelled before: **queue order.**

## 2. New levers and their measured effect

| Lever | Evidence | Effect |
|---|---|---|
| **Size-aware queue order:** agents get the ticket with the shortest *predicted* work next (from intent), and anything waiting > 8 h jumps the line | `analysis/queue_sim.py`: discrete-event simulation, 5 agents, 3 job sizes, 10% size mis-prediction | Mean **wait −31% / −23% / −8%** at utilisation 0.75 / 0.85 / 0.92; mean total time −12% / −14% / −7%; P90 unchanged (±3%); long jobs +0.4–0.8 h; max wait unchanged (guard works) |
| **Approvals v2:** approve or deny straight from the Teams/e-mail notification (signed one-time action, SoD re-checked server-side), reminder at 4 h, named backup approver | Approval wait is 35–55% of privileged time (A5) | Approval-wait cut assumed 55–80% (was 40–70%) |
| **Diagnostics before the question:** if the open question is "new access vs connection problem", the VPN entitlement check answers it (no entitlement → access request), so the employee isn't asked | Deterministic rule already used after creation; moved before the ASK | Fewer questions; no hours claimed |
| **Proactive status + ETA** (from queue position × team throughput) on every status change | Most repeat contacts are "any update?" chasers (to confirm in discovery) | Lowers M3; no hours claimed |
| **Pre-fill fields from diagnostics** (network type, asset tag from endpoint inventory) | — | Fewer fields to type |

**Projected pilot result with queue order + approvals v2** (`python -m analysis.pilot_selection --enhanced`, 20,000 runs):

| Category | Baseline | v1 (P50, P10–P90) | **v1.1 (P50, P10–P90)** |
|---|---:|---:|---:|
| VPN access | 20 h | 10.1 h (8.8–11.4) | **8.5 h (7.3–9.7)** |
| Laptop performance | 22 h | 12.4 h (11.0–13.9) | **11.0 h (9.7–12.4)** |

## 3. System latency

Measured in-process on CPU (`ml-service`, 600 tickets; network hops come on top):

| Path | Before | After | Change |
|---|---:|---:|---:|
| Classify incl. explanation (p50 / p99) | 3.25 / 5.92 ms | **1.27 / 2.59 ms** | −61% |
| Intake analysis: 3 calls (classify + KB + similar) → 1 call `/v1/analyze` | 7.59 / 11.38 ms | **3.71 / 6.16 ms** | −51%, and 2 fewer network round trips |
| Same text classified again (create after analyze, keystroke pauses) | full cost | LRU cache hit | model work ≈ 0 |

Cause: the explanation rebuilt the whole vocabulary list (`get_feature_names_out`, ~2 ms) and re-transformed
the text on every call. Fixed by transforming once and caching the vocabulary.

Changes for the Java and web side (same principles, not measurable in this workspace): use `/v1/analyze`;
reuse the stored analysis at ticket creation (re-run only the pure `DecisionPolicy`, not the model); virtual
threads; cache dashboard KPIs (bootstrap CIs are the expensive part); keyset pagination and fetch joins on
queues; Postgres `LISTEN/NOTIFY` to wake the outbox relay instead of 1 s polling; 350 ms debounce with
request cancellation on the intake page; a k6 load test with a p99 budget in CI. See `OPTIMIZE_PROMPT.md`.

## 4. Dashboard correctness fixes (both were test-data or metric-definition artefacts)
- **M3 "Not yet":** the seed drew requesters from only 240 employees, which made ~17% of tickets look like
  repeats by chance. With 2,400 employees chance repeats are 1–3%; M3 reads control 21% vs pilot 7% (target ≤ 10%).
- **Drift 0.61 flagged:** PSI compared the pilot-scope prediction mix with priors over *all* intents. Comparing
  like with like (pilot intents, renormalised; `pilotPriors` on `GET /v1/model`) gives **0.04**; against the
  first two pilot weeks as a reference window, 0.10. Both under the 0.2 alert line.
