# ADR-0001 · Java/Spring Boot core service + Python ML service
**Status:** accepted · 2026-11-28

**Context.** The solution is for Ericsson, whose cloud-native backend standard is Java/Spring Boot on Kubernetes/Helm with Kafka, and which uses Python for ML. The ML part (scikit-learn, weekly retraining) is most mature in Python. The pilot team is 3 people.

**Decision.** `triage-service` (Java 21, Spring Boot 3.3) owns all business logic: intake, decision policy, workflow, approvals, outbox, KPIs, security. `ml-service` (Python, FastAPI) owns classification, calibration, abstention, knowledge search and similarity behind a small REST contract.

**Consequences.** + Business logic sits on the platform Ericsson teams operate, monitor and staff for. + ML can be retrained and redeployed weekly without touching the core. + The ML service can fail without stopping the desk (circuit breaker → legacy routing). − Two deployables and a network hop (~2 ms). Accepted: the hop is cheap at this load and the failure isolation is worth it.

**Rejected.** All-Python (doesn't fit the platform standard); all-Java ML (Tribuo/Smile: weaker tooling for calibration and research iteration); a microservice per bounded context (operational load too high for 3 people; contexts are package boundaries enforced by ArchUnit instead).
