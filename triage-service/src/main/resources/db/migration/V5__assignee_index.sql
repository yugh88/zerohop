-- "Mine" lists (raised by me OR assigned to me): without this the OR forces a full scan (found at 144k tickets).
create index ix_tickets_assignee on tickets(assignee_id, created_at);
