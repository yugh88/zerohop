-- Hand-written demo requests for the personas (seed/PersonaShowcase) are flagged so pilot measurement ignores them:
-- KPIs, drift and expected-work estimates read real (or simulated-history) tickets only.
alter table tickets add column showcase boolean not null default false;
