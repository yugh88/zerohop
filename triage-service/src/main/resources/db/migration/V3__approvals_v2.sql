-- Approvals v2: named backup approver, delegation timestamp, single-use notification action tokens.
alter table people add column delegate_id varchar(32) references people(id);
alter table approvals add column delegated_at timestamp with time zone;
create table approval_action_tokens (
  token_hash varchar(64) primary key,
  approval_id bigint not null references approvals(id),
  used_at timestamp with time zone not null
);
