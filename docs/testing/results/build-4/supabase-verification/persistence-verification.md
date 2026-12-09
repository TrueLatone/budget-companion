# Persistence verification

PG-03–PG-13 cover synthetic account settings, Budget Period and plan writes,
scheduled tasks, transaction edits and deletions, Dashboard totals, reminder
preferences and SMTP claims. PG-13 starts a second Flask process and reads the
committed address, opt-in and spending from PostgreSQL. PG-15 uses two PostgreSQL
backends for a repeated check-in and injects a failure at the plan-to-schedule
handoff to verify rollback. Review the per-case results for the observed outcome
of each check. Supabase persistence remains unverified. [Local report](automated/local-postgres/report.json) · [Supabase report](automated/supabase/report.json)
