# ADR-0003 · Transactional outbox, Kafka for integration
**Status:** accepted

**Decision.** Every state change writes `ticket_events` + `outbox` in the same DB transaction. A relay publishes to Kafka (`zerohop.ticket-events.v1`, key = ticketId) with `FOR UPDATE SKIP LOCKED`, giving at-least-once delivery; consumers dedupe on `eventId`.

**Why.** No dual-write inconsistency (DB committed but event lost, or the reverse). The existing ITSM tool, notifications and analytics subscribe without coupling. Kafka is off by default in demo/dev (in-process delivery), so the pilot doesn't depend on a Kafka cluster on day 1.
