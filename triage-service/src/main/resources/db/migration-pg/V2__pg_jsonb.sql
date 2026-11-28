-- PostgreSQL only: JSON columns become jsonb (H2 keeps text). Partial index for the outbox relay.
alter table people alter column roles type jsonb using roles::jsonb;
alter table tickets alter column prediction type jsonb using prediction::jsonb;
alter table tickets alter column fields type jsonb using fields::jsonb;
alter table tickets alter column diagnostics type jsonb using diagnostics::jsonb;
alter table ticket_events alter column data type jsonb using data::jsonb;
alter table approvals alter column checks type jsonb using checks::jsonb;
alter table outbox alter column payload type jsonb using payload::jsonb;
alter table analyses alter column result type jsonb using result::jsonb;
drop index ix_outbox_unpublished;
create index ix_outbox_unpublished on outbox(id) where published_at is null;
