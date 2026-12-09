# Migration verification

The canonical migration graph contains a single head, `19a01e000005`, after
`19a01e000004`. The disposable execution uses `db heads`, `db current`,
`db upgrade`, and `db current`, then repeats the upgrade. The earlier Build 4
path uses a separate loopback database seeded at `19a01e000004`. The earlier
preference values and financial data survived upgrade. Live Supabase migration
is blocked at connectivity, so its current revision and starting table inventory
are unknown. [Disposable console](automated/local-postgres.log) · [Historical upgrade results](automated/local-postgres-historical.log) · [Supabase report](automated/supabase/report.json)
