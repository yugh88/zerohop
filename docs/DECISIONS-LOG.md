# Decisions log

Choices the docs did not settle, made while building. Each one is the simplest option consistent with docs 03–09.

| # | Phase | Decision | Why |
|---|---|---|---|
| D1 | 0 | Local build uses the installed JDK 22 with `<java.version>21</java.version>` (`--release 21`). CI and the Docker image use Temurin 21. | JDK 21 is not installed on the build machine (`brew install openjdk@21` to match exactly). Bytecode and API level are 21 either way. |
| D2 | 0 | Maven is not installed; the wrapper (`./mvnw`, Maven 3.9.9, `only-script`) was generated from a temporary Maven download. | Spec section 1 asks for the wrapper; nothing else needs a global `mvn`. |
| D3 | 1 | Port 8000 (and 5173) were taken by another local project during the build, so ml-service was verified on port 8010. The defaults stay 8000/5173/8080. | Did not stop someone else's processes. |
| D4 | 2 | `taxonomy.json` gained a `routing` block (`triageTeam`, `securityTeam`, `fallbackCategory`, `provisioningFallbackTeam`). | Non-negotiable 6: Java must not hard-code `service_desk`, `security_ops`, `other_unclear` or `iam_access`. The Python loader ignores the new key; ml-service tests still pass. |
| D5 | 2 | Added a `settings_audit` table to V1 (append-only: at, actor, key, old, new). | Every admin change must be audited (doc 04, doc 07 section 8), but `ticket_events.ticket_id` is `not null`, so setting changes cannot go there. |
| D6 | 2 | H2 URLs use `NON_KEYWORDS=KEY,VALUE`; the PostgreSQL URL uses `stringtype=unspecified`. | The spec's `settings(key, value)` columns are keywords in H2 2.x; JSON text has to bind to the `jsonb` columns that V2 creates. |
| D7 | 2 | The JaCoCo gate (80% lines on `routing`, `workflow`, `approvals`) is configured from phase 2 but switched on in phase 8 (`jacoco.check.skip`). | The build prompt introduces the gate in phase 8; before that the packages only hold entities. |
| D8 | 2 | Statuses, arms and approval statuses are stored lower-case (`queued`, `treatment`), as in `demo-seed.json`. The API returns statuses lower-case and decisions/arms upper-case, as in the AnalyzeResponse example. | Matches the seed and the spec's JSON examples. |
