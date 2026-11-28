-- ZeroHop schema (docs/08 section 3). Runs on PostgreSQL 16 and on H2 (MODE=PostgreSQL).
-- JSON columns are text here; db/migration-pg/V2 converts them to jsonb on PostgreSQL.
create table people (
  id varchar(32) primary key, name varchar(120) not null, email varchar(160) not null,
  roles text not null,
  team varchar(40), manager_id varchar(32) references people(id), site varchar(60), title varchar(80)
);
create table tickets (
  id bigserial primary key,
  requester_id varchar(32) not null references people(id),
  text text not null,
  selected_category varchar(40) not null,
  intent varchar(40), category varchar(40) not null, team varchar(40) not null,
  status varchar(24) not null, arm varchar(12) not null,
  pilot boolean not null default false, privileged boolean not null default false,
  routing_decision varchar(24) not null,
  prediction text, fields text, diagnostics text,
  assignee_id varchar(32) references people(id),
  priority int not null default 3,
  reroute_count int not null default 0, reopen_count int not null default 0, duplicate_count int not null default 0,
  outcome varchar(40), csat int,
  created_at timestamp with time zone not null, updated_at timestamp with time zone not null,
  first_assigned_at timestamp with time zone, resolved_at timestamp with time zone, closed_at timestamp with time zone,
  sla_due_at timestamp with time zone,
  idempotency_key varchar(64) unique,
  seeded boolean not null default false,
  version int not null default 0
);
create index ix_tickets_team_status on tickets(team, status);
create index ix_tickets_requester_created on tickets(requester_id, created_at);
create index ix_tickets_created on tickets(created_at);
create table ticket_events (
  id bigserial primary key, ticket_id bigint not null references tickets(id),
  at timestamp with time zone not null, actor_id varchar(32) not null, type varchar(40) not null, data text
);
create index ix_events_ticket on ticket_events(ticket_id);
create index ix_events_at on ticket_events(at);
create table approvals (
  id bigserial primary key, ticket_id bigint not null references tickets(id),
  approver_id varchar(32) not null references people(id),
  action varchar(120) not null, status varchar(16) not null,
  escalation_level int not null default 0,
  requested_at timestamp with time zone not null, reminded_at timestamp with time zone,
  decided_at timestamp with time zone, reason text, checks text
);
create index ix_approvals_approver_status on approvals(approver_id, status);
create table outbox (
  id bigserial primary key, event_id varchar(36) not null unique, aggregate_id bigint not null,
  type varchar(60) not null, payload text not null,
  created_at timestamp with time zone not null, published_at timestamp with time zone, attempts int not null default 0
);
create index ix_outbox_unpublished on outbox(published_at);
create table settings (key varchar(60) primary key, value text not null, updated_at timestamp with time zone not null, updated_by varchar(32) not null);
create table reroute_feedback (
  id bigserial primary key, ticket_id bigint not null references tickets(id), at timestamp with time zone not null, by_id varchar(32) not null,
  from_team varchar(40) not null, to_team varchar(40) not null, from_intent varchar(40), to_intent varchar(40),
  reason varchar(40) not null, text text not null, routing_decision varchar(24) not null, model_confidence double precision
);
create table analyses (
  id varchar(36) primary key, requester_id varchar(32) not null, text text not null, selected_category varchar(40),
  result text not null, created_at timestamp with time zone not null
);
create index ix_analyses_created on analyses(created_at);
-- Append-only audit of admin setting changes (ticket_events needs a ticket; settings changes have none).
create table settings_audit (
  id bigserial primary key, at timestamp with time zone not null, actor_id varchar(32) not null,
  key varchar(60) not null, old_value text, new_value text not null
);
create index ix_settings_audit_at on settings_audit(at);
