# 06 · Risks, assumptions, and what we do if it doesn't work (case task 6)

## 1. Risks

| # | Risk | Likelihood / impact | Early signal | Mitigation |
|---|---|---|---|---|
| R1 | **Historical labels are noisy**: final resolving team ≠ correct team (tickets closed by whoever picked them up) | M / H | Analyst κ < 0.6; model accuracy on corrected sample ≪ on raw | Weak labelling + 2,000 analyst-corrected tickets; train robust to ~3% noise (tested); evaluate on clean set only |
| R2 | **Model routes confidently and wrongly** | L / H | Precision proxy < 95% | Wilson-bound thresholds, minimum-evidence rule, ask/triage below threshold, agent re-route, auto-downgrade to ASSIST |
| R3 | **Approver latency becomes the bottleneck** (privileged VPN) | H / M | Approval P90 > 24 h | One-click approval with pre-checks; reminder at 8 h; escalation at 24 h; delegation; dashboard per approver |
| R4 | **Agents don't trust or follow the routing**, re-route by habit | M / M | Re-routes with reason "other"; re-route of high-confidence tickets | Explanations on every decision; agents co-design reason codes; ASSIST phase before AUTO; weekly review of disputed tickets |
| R5 | **Employees bypass the new intake** (email/phone) | M / M | Share of pilot tickets via other channels | Make the new path faster (guided fixes, fewer questions); channel teams use the same intake for phone calls |
| R6 | **Self-service scripts cause harm** | L / H | Script failure rate, reopen after script | Allow-list only reversible, non-privileged scripts owned by EUC; dry-run in test ring first |
| R7 | **PII / confidential data in ticket text** | M / H | — | PII redaction before features and training; data stays on-prem; no external LLM; retention policy for training exports |
| R8 | **Drift**: new VPN client or Windows release changes ticket language | M / M | PSI > 0.2; coverage drop | Weekly retrain from corrections; drift alert; release calendar fed to the pilot lead |
| R9 | **Unresolved tickets rise** because auto-closure hides problems | L / H | M4 guardrail | Confirm-to-close, auto-close only after 72 h with one-click reopen; M4 is a hard stop criterion |
| R10 | **3 people are not enough** | M / M | Plan slip > 1 week | Scope fixed to 2 categories; buy-not-build for connectors (use existing IAM/MDM APIs); cut list ready (section 4) |
| R11 | **Integration with the existing ticketing tool** is slower than expected | M / M | Week-4 integration test fails | Start as a front door that creates tickets in the existing tool via API; ticket data mirrored by events |
| R12 | **The org-wide < 10 h target is read as a pilot promise** | H / M | Stakeholder messaging | Say it upfront: pilot proves the mechanism; projection shows < 10 h after wave 3 (doc 01, section 5) |

## 2. Key assumptions
A1–A7 in doc 01 are the quantitative ones, each with its validation method. Operating assumptions:
- Directory data (manager, active status) is accurate enough to pick approvers. *Validate: sample 100 employees in week 1.*
- IAM and endpoint tools expose read APIs for diagnostics and a write API for VPN group membership. *Validate: technical spike, week 2.*
- Resolver teams accept intent-based queues and the reason-code discipline. *Validate: team-lead workshop, week 2.*
- The 3 pilot people are dedicated (not 30% each).

## 3. If the pilot does not improve the target metrics

**First: diagnose, don't guess.** The time decomposition (doc 02, step 2) is re-run every week for both arms. It shows *which component* failed to move:

| What we see | Likely cause | Response |
|---|---|---|
| M2 (misrouting) improved, M1 (time) didn't | Bottleneck is not routing: queue wait, approval, or capacity | Move effort to approvals (R3) or queue management (WIP limits, staffing to arrival curve). Routing gains are kept |
| M2 didn't improve | Model or intake problem | Check precision proxy and ask/triage rates; relabel with the reason codes collected; raise thresholds (more asking); fix taxonomy if reasons show team boundaries are the issue |
| Self-resolve rate far below A4 | Fixes not relevant or not trusted | Rewrite articles with the resolver teams from real tickets; measure "shown → clicked → fixed" funnel per article |
| M4 (unresolved) got worse | Over-automation or auto-closure | **Immediate:** switch to ASSIST, disable auto-close; root-cause before resuming |
| Treatment ≈ control on everything | Treatment not actually delivered (adoption) or hypothesis wrong | Check exposure (share of treatment tickets that went through the new flow). If exposure is fine, the hypothesis is rejected; write it up and redirect budget to the dominant cause found in discovery |

**Rollback is always one switch away:** the kill switch sets every category to `LEGACY` instantly. No data migration; tickets in flight keep their current team.

## 4. Trade-offs we chose deliberately
| Choice | We gave up | We gained |
|---|---|---|
| Classical calibrated model, not LLM | Some long-tail understanding | Explainability, ~1 ms CPU inference, no data leaving the network, fast retraining |
| Ask the employee when unsure | One extra click for ~5–10% of tickets | Avoiding ~10 h misroutes on exactly the hardest tickets |
| Randomised A/B | Half the pilot population waits for the benefit for 6 weeks | Causal evidence for the scale-up decision |
| Pilot scope by intent, not by picked category | Slightly more complex scoping | Catches pilot-type tickets hidden in "Other" (~30% of "Other") |
| Human approval for privileged actions, automation around it | Some time stays on the approver's desk | Compliance with the constraint; still ~55% approval-wait reduction |
| Two services (Java core, Python ML) | One more deployable | Each part on the stack that suits it; ML can fail without stopping the desk |

**Cut list if behind schedule** (in this order): hardware swap booking, CSAT survey (use reopen as proxy), Kafka publishing (keep the outbox, add the relay later), drift monitor UI (keep the alert).
