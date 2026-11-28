# 04 · Which decisions are automated and which stay with a human (case task 4)

**Test used for every decision:** automate it only if it is (1) **reversible**, or cheap to correct, (2) **measurable**, so we can see when it goes wrong, and (3) **not a privileged or policy decision.** If any of the three fails, a human decides and the system prepares everything so the decision takes seconds.

## Decision-rights matrix

| Decision | Who decides | Guardrail | Why |
|---|---|---|---|
| Which intent/team a ticket goes to, when confident | **Automated** | Per-intent threshold (95% precision at Wilson LB) + ≥ 3 informative words; agent can re-route with a reason | Reversible (re-route), measured (re-route rate), not privileged |
| Which of 2–4 intents applies, when ambiguous | **Employee** (one question) | Options come from the model; choice is logged | The employee knows; asking costs 5 seconds, a misroute costs ~10 h |
| Routing of unclear tickets | **Human** (Service Desk triage) | Top-3 suggestions shown | Model isn't confident; guessing creates misroutes |
| Linking a new contact to an open ticket | **Employee confirms** the suggestion | Similarity ≥ 0.55, same category, last 7 days | Wrong merges hide issues, so it's never silent |
| Showing a guided fix | **Automated** | Only articles owned and reviewed by the resolver team | Information only, no action taken |
| Running a self-service remediation (disk clean-up, health check, network reset, Teams reset) | **Employee clicks** | Allow-listed, non-privileged, reversible scripts only | Acts on their device; consent is explicit |
| Collecting diagnostics | **Automated** | Read-only; minimum necessary fields; shown to the employee | Read-only, no risk |
| Correcting intent from diagnostics (e.g. not in VPN group → access request) | **Automated** | Logged with evidence; agent can override | Deterministic, explainable rule |
| Creating the approval request and picking the approver | **Automated** | Approver = line manager from directory; separation of duties enforced; never the requester | Routing a request is not granting it |
| **Granting VPN access / any privileged action** | **Human approver** (line manager; escalation to their manager) | SoD; pre-checks shown; reason required on denial; full audit | Case constraint: privileged actions must keep human approval |
| Executing the change after approval | **Automated** (provisioning connector) | Only runs for an `approved` approval tied to that ticket; idempotent; audited; failure falls back to IAM queue | The human decision has been made; doing it by hand only adds waiting time |
| Hardware replacement | **Human** (Hardware Services) | Diagnostics attached | Cost and physical logistics |
| Security incidents (phishing, malware, compromised account) | **Human** (Security Ops), routed by a hard rule | Priority 1, never auto-resolved | Risk |
| Resolving a ticket | **Human agent** (or employee via self-service) | — | Accountability |
| Closing a resolved ticket | **Employee confirms**, or auto-close after 72 h with reopen link | Reopen restores the ticket to its last team | Guards the "no increase in unresolved" objective |
| Promoting a retrained model | **Human** (pilot lead + ML engineer) | Promotion gate: precision ≥ 95% LB, coverage drop ≤ 2 pts, report reviewed | Model changes affect everyone |
| Changing thresholds / routing mode / kill switch | **Human** (admin) | Thresholds can't go below the fitted value; every change audited | Governance |
| Scaling to new categories | **Human** (steering group) | KPI evidence from the A/B test | Business decision |

## Separation of duties (enforced in code, not just policy)
- Approver ≠ requester, and approver ≠ the agent assigned to the ticket.
- An approval can be decided only by its assigned approver (or the escalation approver after escalation).
- The provisioning connector refuses to run without an `approved` approval record for that ticket and action.
- Every approval, denial, escalation, provisioning call and admin change writes an append-only event: who, when, what, and the evidence shown.

## Modes per pilot category (how automation is switched on safely)
| Mode | Behaviour | When |
|---|---|---|
| `LEGACY` | Today's routing; nothing predicted | Kill switch |
| `SHADOW` | Today's routing; prediction logged and scored against actual outcome | Weeks 3–4 |
| `ASSIST` | Prediction shown to a triage agent, who confirms in one click | Weeks 5–6 |
| `AUTO` | Policy routes automatically; ask/triage below threshold | Weeks 7–12, treatment arm only |

Automatic downgrade: if the weekly precision proxy for a category falls below 95%, or drift PSI > 0.2, the category drops from `AUTO` to `ASSIST` and the pilot lead is alerted.
