-- PostgreSQL only. Partial index for team queues (open tickets by team and age).
create index ix_tickets_team_open on tickets(team, created_at)
  where status in ('triage', 'queued', 'in_progress', 'awaiting_employee');

-- Wake the outbox relay right after commit (LISTEN zerohop_outbox); polling stays as the fallback.
create or replace function zerohop_outbox_notify() returns trigger as $$
begin
  perform pg_notify('zerohop_outbox', '');
  return null;
end;
$$ language plpgsql;

create trigger outbox_notify after insert on outbox
  for each statement execute function zerohop_outbox_notify();
