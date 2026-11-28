# 03 · Improved end-to-end handling (case task 3)

Design rule: **every component must earn its place.** Each one is listed with the problem it fixes, the evidence, and the simpler alternative we considered. Where a rule works, we use a rule. ML is used only where text has to be read.

## 1. The flow

```mermaid
flowchart LR
  A[Employee describes the issue<br/>in their own words] --> B{Live analysis<br/>as they type}
  B -->|guided fix found| C[Inline fix<br/>'This fixed it' = self-resolved]
  B -->|open ticket on same issue| D[Add to existing ticket<br/>instead of a new one]
  B --> E{Decision policy}
  E -->|confident + enough evidence| F[Auto-route to the right team<br/>+ ask only the fields that team needs]
  E -->|torn between 2-4 intents| G[One plain-language question<br/>'Which is closer?']
  G --> F
  E -->|unclear| H[Human triage queue<br/>with top-3 suggestions]
  F --> I{Privileged?}
  I -->|no| J[Diagnostics attached automatically<br/>+ self-service remediation offered]
  I -->|yes| K[Pre-checked approval request<br/>to the correct approver, one click]
  K -->|approved| L[Automated provisioning<br/>idempotent, audited]
  K -->|denied| M[Resolved with reason]
  J --> N[Resolver team works the ticket<br/>re-route needs a reason code]
  L --> O[Resolved: employee confirms<br/>or reopens with one click]
  N --> O
  N -.re-route + reason.-> P[(Feedback store)]
  P -.weekly retrain.-> E
```

## 2. Components and why each is needed

| # | Component | Fixes | Evidence | Simpler alternative considered |
|---|---|---|---|---|
| C1 | **Free-text first intake** (category picker removed for pilot intents) | The employee-chosen category is the root input error | Doc 01: one category maps to several teams; "Other" = 30% of misroutes | Better category labels: helps, but still makes the employee know our org chart |
| C2 | **Intent classifier** with calibrated confidence | Reading text to find intent at 12k tickets/week | 32% → ~2% wrong-team rate on auto-routed pilot tickets (synthetic eval) | Keyword rules: we tried. Rules can't handle "VPN slow" vs "laptop slow" or typos. They're kept as safety overrides (C4) |
| C3 | **Abstention: ask or triage** | A confident wrong answer is worse than a question | 9% of tickets are genuinely ambiguous (Bayes ceiling 96.6%) | Always route the top guess: produces exactly the misroutes we're removing |
| C4 | **Deterministic safety rules** before the model | Security incidents must never be auto-filed as "laptop slow" | Policy | — |
| C5 | **Dynamic fields per intent** | First team can't act, so it asks and the ticket waits (repeat contacts) | Repeat-contact % correlates 0.93 with misroute %; A7 | One long generic form: employees abandon it or fill it badly |
| C6 | **Guided fixes (knowledge, BM25 + intent prior)** | Simple, repeatable fixes that still wait in a queue | A4: 12–40% of pilot tickets scriptable | Link to a KB portal: people don't search; showing the fix at the moment of need is what deflects |
| C7 | **Duplicate / repeat-contact detection** | Same issue raised again creates parallel work and noise | 15.6% repeat contacts overall, 18–21% in pilot categories | Ask "is this related to an open ticket?": employees don't know ticket numbers |
| C8 | **Automatic diagnostics** (identity + endpoint) | Agent spends the first touch collecting facts; some "VPN" tickets are really locked accounts | Interviews (to confirm in discovery) | Ask the employee for screenshots: slow, inconsistent |
| C9 | **Diagnostics can correct routing** | Text says "VPN won't connect" but the account isn't in the VPN group, so it's really an access request | Domain logic | — |
| C10 | **Pre-checked privileged approvals** | Approval wait is a large share of privileged time (A5) | Approvals routed to the wrong person, no context, no reminders | Email approvals: no SoD enforcement, no audit, no reminders |
| C11 | **Provisioning after approval** | Approved request waits again for someone to do the change | — | Manual change by IAM: kept as fallback when the connector is down |
| C12 | **Re-route needs a reason code** | No learning signal; misroutes are invisible | — | Free-text reason: can't be aggregated or used for training |
| C13 | **Confirm-to-close + one-click reopen** | Tickets closed unresolved, then the employee raises a new one (counted as repeat) | Objective 2 guardrail: "without increasing unresolved tickets" | Agent closes: no proof it's resolved |
| C14 | **A/B randomised by employee + kill switch + modes** | Can't tell if the pilot caused the change; need a safe rollback | — | Before/after comparison: confounded by seasonality, staffing, releases |
| C15 | **Pilot dashboard (KPIs + guardrails + model health)** | Pilot decisions need evidence, weekly | — | Monthly reports: too slow for a 12-week pilot |

## 3. Pilot scope = by intent, not by the category the employee picked

A ticket is in the pilot if its **predicted or confirmed intent** belongs to VPN access or Laptop performance, *whatever category the employee picked*. This is how the pilot catches pilot-type tickets filed as "Other / unclear" or under the wrong category. Out-of-scope intents follow today's process unchanged; the model still logs its prediction in shadow mode, which builds the evidence for wave 2.

## 4. Decision policy (identical in Java `DecisionPolicy` and the Python seed mirror)

```text
input: text, selectedCategory, classification c (from ml-service, may be absent), settings
1  if safetyRule(text) matches          -> RULE  (e.g. phishing/malware -> security_ops, priority 1)
2  if arm == control or mode == LEGACY  -> LEGACY (selectedCategory -> default team)
3  if c is absent (ml-service down)      -> LEGACY (circuit-breaker fallback; desk keeps working)
4  inPilot = intent(c.top1).pilot OR selectedCategory in pilotCategories
   if not inPilot                         -> LEGACY (prediction logged = shadow)
5  if mode(category) == SHADOW           -> LEGACY (prediction logged)
6  if c.aboveThreshold                   -> AUTO   (confidence >= per-intent threshold AND >= 3 informative words)
                                             in ASSIST mode: AUTO becomes "suggested" - a triage agent confirms
7  options = askOptions(c)                  // top-3 with p >= 0.05, plus pilot siblings of top-1, max 4
   if |options| >= 2                     -> ASK    (one question; employee's choice = confirmed intent, confidence 1.0)
   if |options| == 1 and c.confidence >= 0.9 -> AUTO
8  otherwise                              -> TRIAGE (Service Desk queue with top-3 suggestions)
```

Why these thresholds: the per-intent threshold is the lowest confidence at which **the Wilson 95% lower bound of precision is ≥ 95%** on held-out data. That means small intents automatically get stricter thresholds. Thresholds are re-fit on every retrain and shown on the Ops page; an admin can raise (never lower below the fitted value) a threshold per intent.

## 5. Resolution automation, per pilot intent

| Intent | Team | Automation | Human |
|---|---|---|---|
| VPN new access *(privileged)* | Identity & Access | Pre-checks (active employee, manager exists, not already a member, profile allowed for role); approval request to line manager; reminder at 8 h; escalation to manager's manager at 24 h; on approval, provisioning connector adds the group; employee notified | **Manager approves or denies.** IAM handles connector failures and exceptions |
| VPN connectivity | Network Ops | Identity diagnostics (account locked? in VPN group? MFA enrolled? client version); guided fixes; network reset self-service | Network engineer for real faults |
| VPN MFA | Identity & Access | MFA re-registration self-service | IAM for identity proofing |
| Laptop slow | End-User Computing | Endpoint diagnostics (CPU, RAM, disk, uptime, pending updates, crash count); health-check self-service | EUC engineer |
| Laptop disk full | End-User Computing | Disk clean-up self-service (reversible, temp files only) | EUC if clean-up fails |
| Laptop hardware | Hardware Services | Diagnostics attached (battery health, crash events); asset tag captured; swap booking | **Hardware swap decision** |

**Diagnostics that correct routing (C9):** `vpn_connectivity` + not in any VPN group → converted to `vpn_new_access` (approval flow). `vpn_connectivity` / `vpn_mfa` + account locked → `password_reset`. `laptop_slow` + battery health < 60% or ≥ 3 thermal shutdowns → `laptop_hardware`. Every correction is an event with the finding as evidence.

## 6. Feedback loop (how accuracy keeps improving)
1. Every re-route stores `(text, from intent/team, to intent/team, reason, decision type, confidence)`.
2. Weekly: retrain on history + corrections, then evaluate on a frozen test set plus last week's corrected tickets. **Promote only if** auto-route team precision ≥ 95% (Wilson LB) and coverage doesn't drop by more than 2 points. Otherwise keep the current model.
3. Drift monitor: Population Stability Index (PSI) of the predicted-intent mix (last 7 days vs training prior). PSI > 0.2, or a weekly precision proxy (auto-routed and not re-routed) below 95%, raises an alert. Policy: switch the affected category to ASSIST mode until reviewed.

## 7. Why not an LLM in the pilot
Short texts, a closed set of 11 labels and plenty of labelled history favour a calibrated linear model. It runs in about 1 ms on CPU, needs no external data transfer, gives an explanation for every decision and retrains in seconds. All 9 linear candidates are within ~2 points of the 96.6% ceiling. The remaining errors come from tickets that are genuinely ambiguous, which a bigger model can't resolve but a question to the employee can. An LLM (on-prem, behind the same `classify` contract) is a wave-2 option for the long tail of "Other" and for drafting replies. **Its benefit would need to be shown with the same benchmark harness** (`ml-service/zerohop_ml/ml/benchmark.py`) on real data.
