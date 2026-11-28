# ADR-0006 · Human approval for privileged actions, automated everything around it
**Status:** accepted

**Decision.** The system pre-checks, picks the approver, reminds and escalates; the human approves or denies; on approval a provisioning port executes idempotently. SoD is enforced in code. Provisioning refuses to run without an approved approval for that ticket and action.

**Why.** The case requires human approval for privileged actions. Approval *waiting time*, not the decision itself, is where hours go (assumption A5), and that is what automation removes.
