# 02 · How we find out why requests are misrouted and delayed (case task 2)

Principle: **measure before building.** Weeks 1–2 of the pilot turn every assumption in doc 01 into a measured number. Steps 1–3 need only the historical data the case says exists (ticket descriptions, final resolving team) plus the assignment and status timestamps every ticketing tool keeps.

## Step 1 · Rebuild each ticket's journey (process mining) — days 1–3
- Export 6 months of tickets for all categories: `ticket_id, created, selected_category, description, every assignment change (from_team, to_team, time), every status change (time), resolved, reopened, final_resolving_team`.
- Build an **event log** (case = ticket, activity = assigned-to-team / status, timestamp).
- Outputs:
  - **Hand-off graph:** a team-to-team matrix of reassignments, weighted by count and time lost. It shows *where* tickets bounce. Hypothesis: VPN → Network ↔ IAM, Laptop → EUC ↔ Hardware.
  - **Reassignment distribution:** 0 / 1 / 2+ hand-offs per category; the "ping-pong" share.
  - **Baseline re-measurement (A1):** mean, P50 and P90 resolution, computed from timestamps, not from the reported 18 h.

## Step 2 · Break resolution time into where it goes — days 3–5
For every resolved ticket in the two pilot categories:

```
resolution = queue wait at first team
           + hand-off penalty (time in wrong queue(s) + re-triage)     -> A2
           + waiting for employee (info requested)                       -> A7
           + waiting for approval (privileged only)                      -> A5
           + hands-on work
           + waiting for confirmation / closure
```

A stacked bar per category and intent shows **which component dominates**. That decides where the solution's effort goes: routing, intake quality, approvals, or plain capacity.

## Step 3 · Text analytics on the descriptions — days 4–8
- **Confusion matrix: employee-selected category × final resolving team.** This directly measures how coarse the categories are. For example, the share of "VPN access" tickets resolved by Network Ops versus IAM.
- **Cluster "Other / unclear"** (TF-IDF + k-means, read the top terms) to see which real types hide there and in what proportion (A6).
- **Label a stratified sample** of 400 misrouted tickets (pilot categories) with a root-cause code. Two analysts label independently and we report Cohen's κ for agreement:
  - wrong category chosen by the employee (UX problem)
  - category is right but maps to several teams (taxonomy problem: our main hypothesis)
  - key information missing, so the first team couldn't act (intake problem)
  - routing rule outdated or wrong (configuration problem)
  - team boundary unclear and both teams reject the ticket (operating-model problem)
- **Weak labelling for intents:** keyword rules plus final resolving team, then the analyst corrects 2,000 tickets. This is the clean training set for the classifier (the case gives final teams, not intents).

## Step 4 · Ask the people involved — days 5–10 (in parallel)
- **Shadow a triage shift** (half a day each at Service Desk, Network Ops and EUC): watch real tickets get re-routed.
- **Short interviews:** 6 agents (what info is always missing? which tickets do you bounce?), 4 approvers (how do approval requests reach you, and why are they slow?), 2 team leads.
- **Employee pulse survey:** 5 questions to employees who raised a VPN or laptop ticket in the last month (could you find the right category? how many times were you contacted?).

## Step 5 · Rank the causes and decide — day 10
- **Pareto** of root-cause codes, weighted by hours lost (step 2 × step 3).
- Fix order by `hours recovered ÷ effort`. Write down which assumptions held, which didn't, and update the projection (`analysis/pilot_selection.py`) with the measured values. **This is the go/no-go gate for building.**

## What would change the plan
| Finding | Change |
|---|---|
| Hand-offs explain < 15% of time; queue wait dominates | Lead with capacity/queue changes (staffing by arrival pattern, WIP limits); routing becomes secondary |
| Approval wait dominates VPN time | Put approval UX first (one-click, delegation, reminders), ahead of the classifier |
| "Wrong category chosen" dominates (not taxonomy) | Change the employee intake first (free-text plus suggestion); the classifier matters less |
| Labels too noisy (κ < 0.6) | Fix the taxonomy and team definitions before training anything |

## Discovery outputs (artefacts)
1. Measured baseline per category and intent, with P50/P90
2. Hand-off graph and time decomposition charts
3. Root-cause Pareto with agreement score
4. Labelled training set + intent taxonomy v2 (`contracts/taxonomy.json`)
5. Updated projection with measured assumptions, and a go/no-go note
