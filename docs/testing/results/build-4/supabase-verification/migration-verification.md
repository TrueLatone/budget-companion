# Migration verification

The canonical migration graph contains a single head, `19a01e000005`, after
`19a01e000004`. The disposable execution uses `db heads`, `db current`,
`db upgrade`, and `db current`, then repeats the upgrade. The earlier Build 4
path uses a separate loopback database seeded at `19a01e000004`. The earlier
preference values and financial data survived upgrade. The harness retest
also compared reflected schema signatures before and after the second
disposable upgrade and found them identical. [Disposable console](automated/local-postgres.log) · [Historical upgrade results](automated/local-postgres-historical.log) · [Replay retest](automated/session-harness-local-retest/results/report.json)

The Supabase Session pooler retest reached PostgreSQL 17.12 and inspected the
starting catalog. It found **no Alembic revision** and zero application tables
in `public`. The default-grant check blocked the live upgrade before any DDL
or fixture writes. The expected head remains `19a01e000005`. [Live preflight](automated/supabase-session/preflight-access-review/report.json)
