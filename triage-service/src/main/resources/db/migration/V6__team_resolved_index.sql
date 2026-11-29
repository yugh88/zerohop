-- ETA throughput (team tickets resolved in the last 7 days) runs on every status change; found at 144k tickets.
create index ix_tickets_team_resolved on tickets(team, resolved_at);
