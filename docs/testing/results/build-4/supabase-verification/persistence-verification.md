# Persistence verification

PG-03–PG-13 cover synthetic account settings, Budget Period and plan writes,
scheduled tasks, transaction edits and deletions, Dashboard totals, reminder
preferences and SMTP claims. PG-13 starts a second Flask process and reads the
committed address, opt-in and spending from PostgreSQL. PG-15 uses two PostgreSQL
backends for a repeated check-in and injects a failure at the plan-to-schedule
handoff to verify rollback.

On Supabase, the fresh-process retest read the current email, persisted opt-in
and 20,001 VND of spending. PG-14 verified SQLSTATEs `23505`, `23503` and
`23514`, then confirmed that rolling back a savepoint restored the synthetic
task and its reminder ledger row. In PG-15, an injected scheduling failure
left the plan generated and its tasks absent. Two distinct PostgreSQL backends
submitted one retry key and committed exactly one 1,999 VND purchase. The
verification used records scoped to the same synthetic run. [Initial live report](automated/supabase-live/results/report.json) · [Targeted live retest](automated/supabase-live/retest/report.json) · [Disposable PostgreSQL report](automated/local-postgres/report.json)
