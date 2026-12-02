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
| **Size-aware queue order:** agents get the ticket with the shortest *predicted* work next (from intent), and anything waiting > 8 h jumps the line | `analysis/queue_sim.py`: discrete-event simulation, 5 agents, 3 job sizes, 10% size mis-prediction | Mean **wait −31% / −23% / −8%** at utilisation 0.75 / 0.85 / 0.92; mean total time −12% / −14% / −7%; P90 within +4% (re-run: −8% / +3.6% / +1.5%); long jobs +0.4–0.8 h; max wait unchanged (guard works) |
| **Approvals v2:** approve or deny straight from the Teams/e-mail notification (signed one-time action, SoD re-checked server-side), reminder at 4 h, named backup approver | Approval wait is 35–55% of privileged time (A5) | Approval-wait cut assumed 55–80% (was 40–70%) |
| **Diagnostics before the question:** if the open question is "new access vs connection problem", the VPN entitlement check answers it (no entitlement → access request), so the employee isn't asked | Deterministic rule already used after creation; moved before the ASK | Fewer questions; no hours claimed |
| **Proactive status + ETA** (from queue position × team throughput) on every status change | Most repeat contacts are "any update?" chasers (to confirm in discovery) | Lowers M3; no hours claimed |
| **Pre-fill fields from diagnostics** (network type, asset tag from endpoint inventory) | — | Fewer fields to type |

**Projected pilot result with queue order + approvals v2** (`python -m analysis.pilot_selection --enhanced`, 20,000 runs):

| Category | Baseline | v1 (P50, P10–P90) | **v1.1 (P50, P10–P90)** |
|---|---:|---:|---:|
| VPN access | 20 h | 10.3 h (9.0–11.7) | **8.8 h (7.5–10.2)** |
| Laptop performance | 22 h | 14.4 h (13.1–15.8) | **13.0 h (11.7–14.4)** |

## 3. System latency

Measured in-process on CPU (`ml-service`, 600 tickets; network hops come on top):

| Path | Before | After | Change |
|---|---:|---:|---:|
| Classify incl. explanation (p50 / p99) | 3.25 / 5.92 ms | **1.27 / 2.59 ms** | −61% |
| Intake analysis: 3 calls (classify + KB + similar) → 1 call `/v1/analyze` | 7.59 / 11.38 ms | **3.71 / 6.16 ms** | −51%, and 2 fewer network round trips |
| Same text classified again (create after analyze, keystroke pauses) | full cost | LRU cache hit | model work ≈ 0 |

Cause: the explanation rebuilt the whole vocabulary list (`get_feature_names_out`, ~2 ms) and re-transformed
the text on every call. Fixed by transforming once and caching the vocabulary.

Re-measured on the build machine after applying the patch (600 seed texts, warm, the v1.0 code path rebuilt
faithfully): classify + explanation **2.35 → 0.86 ms p50 (−64%)**; explanations identical on 400/400 texts.

### 3.1 Measured end-to-end (k6, `deploy/perf/intake.js`)
Same script, same machine (11 CPUs, 8 GB for Docker), `docker compose` stack (PostgreSQL 16, Kafka, ml-service,
triage-service `pg,kafka,demo`, nginx), demo seed. 2 minutes at **50 req/s analyze + 10 req/s create** (each create
runs analyze → answers the question if asked → fills required fields → POST with an Idempotency-Key).
Budgets: analyze p95 < 100 ms, p99 < 250 ms; create p99 < 300 ms; errors < 0.1%.

| Path | v1.0.0 p50 / p95 / p99 | **v1.1 p50 / p95 / p99** | Change (p99) |
|---|---:|---:|---:|
| `POST /api/intake/analyze` | 12.7 / 20.6 / 35.6 ms | **10.2 / 14.0 / 20.0 ms** | −44% |
| `POST /api/tickets` | 9.1 / 15.4 / 20.8 ms | **15.0 / 21.5 / 30.9 ms** | +49% (still 10× inside budget) |
| Errors | 0 of 8,403 | **0 of 8,403** | |

Analyze is faster (one ML round trip, cheaper explanation). Create is slower because v1.1 does more per ticket on
purpose: diagnostics before validation, question rules, the ETA, and a status notification per change. The first v1.1
run measured create p99 **76 ms**: the ETA loaded the whole team queue as entities and ordered it in O(n²), three times
per create. Fixed (O(n log n) dispatch proved equal to the reference on random queues, a five-column query, ETA once
per view), giving the 30.9 ms above.

### 3.2 At full case volume (144,049 tickets)
`python -m zerohop_ml.seed_export --sample 1.0 --employees 20000` generates the case at full volume: 12,000 tickets a
week for 12 weeks (493k events, 21k people, 38k approvals, 179 MB in PostgreSQL). The streaming seeder loads it in
**23.3 s**. Then the same k6 run (20,000 employees):

| Path | p50 / p95 / p99 | Budget |
|---|---:|---|
| `POST /api/intake/analyze` | 10.4 / 14.3 / 20.9 ms (a later run right after a container rebuild: 9.8 / 19.6 / 53.4) | p95 < 100, p99 < 250 ✓ |
| `POST /api/tickets` | 24.8 / 43.6 / 75.6 ms | p99 < 300 ✓ |
| Errors | 0 of 8,401 | < 0.1% ✓ |

| Screen at 144k tickets | Cold | Cached (60 s TTL) |
|---|---:|---:|
| Pilot dashboard summary (both categories, bootstrap CIs) | 886 ms | 5.3 ms |
| Weekly series / routing matrices | 159 / 185 ms | 4.2 / 6.8 ms |
| Model health (drift) | 332 ms | **82 → 6.9 ms** after caching drift |
| My requests | **82 → 7.8 ms** after an index on `tickets(assignee_id, created_at)` | |
| Team queue / Take next | 9.5 ms / 72 ms | |

Found only at this volume and fixed: "mine" (`requester OR assignee`) scanned the whole table (V5 index); the ETA's
throughput count scanned the team's history on every status change (V6 index on `tickets(team, resolved_at)`:
7.3 → 0.36 ms); the drift tile was not cached. The outbox publishes within **290 ms** of commit via `LISTEN/NOTIFY`
(polling alone allowed up to 5 s).

**Outcome at full volume (simulated, same model as the demo seed):** VPN 20.1 → 9.7 h, Laptop 22.8 → 13.1 h,
misrouting 36% → 2.6%, repeat contacts 21.7% → 11.0%, CSAT 3.16 → 4.09, drift 0.01 (not flagged). Laptop sits just
above its 13 h target and M3 just above 10% at this scale, so both tiles read "Not yet": the simulation includes v1.0's
mechanics only; the v1.1 flow levers (queue order, approvals v2, diagnostics before the question) are in the projection
(section 2), not in the seed.

## 3.3 v1.2 UI ("warm glass") gates
Lighthouse 12.2 on the production build (`vite preview`), right persona per page, Chrome headless:

| Page | Form | Performance | Accessibility | Best practices | LCP | CLS | TBT |
|---|---|---:|---:|---:|---:|---:|---:|
| Get help | desktop | 100 | 100 | 100 | 0.3 s | 0.004 | 0 ms |
| Get help | mobile | 100 | 100 | 100 | 1.4 s | 0 | 0 ms |
| Queue | desktop | 100 | 100 | 100 | 0.4 s | 0 | 0 ms |
| Queue | mobile | 100 | 100 | 100 | 1.2 s | 0 | 0 ms |
| Dashboard | desktop | 100 | 100 | 100 | 0.4 s | 0.037 | 0 ms |
| Dashboard | mobile | 93 | 100 | 100 | 1.5 s | 0.165 | 10 ms |

The first Dashboard run scored 76 on mobile (CLS 0.77): tiles, routing mix and model health appeared from nothing.
Same-size skeletons and reserved heights fixed it. Bundle (gzip): JS 85.7 → 101.2 kB (main 79.1 → 90.7, Dashboard
4.1 → 5.3, Ops 2.5 → 3.0, new approve-from-link page 2.2), CSS 4.9 → 14.3 kB; fonts 92 KB woff2 (latin only, four
files, cached). Budget: JS ≤ 200 kB.

## 4. Dashboard correctness fixes (both were test-data or metric-definition artefacts)
- **M3 "Not yet":** the seed drew requesters from only 240 employees, which made ~17% of tickets look like
  repeats by chance. With 2,400 employees chance repeats are 1–3%; M3 reads control 21% vs pilot 7% (target ≤ 10%).
- **Drift 0.61 flagged:** PSI compared the pilot-scope prediction mix with priors over *all* intents. Comparing
  like with like (pilot intents, renormalised; `pilotPriors` on `GET /v1/model`) gives **0.04**; against the
  first two pilot weeks as a reference window, 0.10. Both under the 0.2 alert line.
