# Persistence verification

PG-03–PG-13 cover synthetic account settings, Budget Period and plan writes,
scheduled tasks, transaction edits and deletions, Dashboard totals, reminder
preferences and SMTP claims. PG-13 starts a second Flask process and reads the
committed address, opt-in and spending from PostgreSQL. PG-15 uses two PostgreSQL
backends for a repeated check-in and injects a failure at the plan-to-schedule
handoff to verify rollback. Review the per-case results for the observed outcome
of each check. The live Session pooler test verified Flask startup and recovery
from a closed pooled connection. The access check stopped before fixture
creation, so the Supabase persistence, restart-with-data, constraints and
concurrency cases remain unverified. [Local report](automated/local-postgres/report.json) · [Live health evidence](automated/supabase-session/health-report.json) · [Live preflight](automated/supabase-session/preflight-access-review/report.json)
