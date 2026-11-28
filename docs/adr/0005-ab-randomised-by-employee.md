# ADR-0005 · A/B randomised by employee with a stable hash
**Status:** accepted

**Decision.** arm = SHA-256(salt:employeeId) mod 10000 < share. The same function is used in Java and in the Python seed.

**Why.** Causal evidence for the scale decision, without seasonality, staffing or release confounding. Employee-level (not ticket-level) randomisation keeps each person's experience consistent and avoids contamination. ~393 tickets per arm per category detects a 20% change in resolution time: under one week of data.
