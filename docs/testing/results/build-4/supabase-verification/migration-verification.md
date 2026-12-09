# Migration verification

The canonical migration graph contains a single head, `19a01e000005`, after
`19a01e000004`. The disposable execution uses `db heads`, `db current`,
`db upgrade`, and `db current`, then repeats the upgrade. The earlier Build 4
path uses a separate loopback database seeded at `19a01e000004`. The earlier
preference values and financial data survived upgrade. The harness retest
also compared reflected schema signatures before and after the second
disposable upgrade and found them identical. [Disposable console](automated/local-postgres.log) · [Historical upgrade results](automated/local-postgres-historical.log) · [Replay retest](automated/session-harness-local-retest/results/report.json)

The initial Session pooler preflight reached PostgreSQL 17.12 with no Alembic
revision and zero application tables. It blocked migration on the default-grant
check. After scoped remediation, the verified test project passed preflight.
The live upgrade applied the canonical chain to its single head,
`19a01e000005`. A second upgrade kept the revision and reflected schema
signature identical. The catalog contains the 14 application tables and
`alembic_version`. [Historical blocker](automated/supabase-session/preflight-access-review/report.json) · [Passed preflight](automated/supabase-live/pre-migration-preflight.json) · [Live Alembic console](automated/supabase-live/console.log)
