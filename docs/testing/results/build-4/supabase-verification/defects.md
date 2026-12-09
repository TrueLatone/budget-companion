# Defects and retests

| ID | Expected and observed | Resolution and evidence |
| --- | --- | --- |
| KAN93-NET-01 | The configured Supabase test URI should reach PostgreSQL. The direct endpoint has only an AAAA record and the workstation has no IPv6 route. | Use the official Session pooler URI for the same test project on the IPv4-only workstation. Direct DNS and socket evidence is saved. Supabase retest is blocked pending a reachable test connection. |
| KAN93-TEST-01 | The harness should validate the Alembic head. Alembic wrote the head to its configured stream outside the Click capture, so the first validation stopped despite a successful command. | Validate CLI exit codes and confirm the revision through the migration graph and PostgreSQL connection. [Initial log](automated/local-postgres-initial.log) · [Retest](automated/local-postgres.log) |
| KAN93-TEST-02 | Migrated partial expression indexes should match the model. PostgreSQL reflected `trim(column)` as `TRIM(BOTH FROM column)`, producing apparent remove/add pairs. | Compare uniqueness, predicate and normalized expressions for the two exact named indexes. All other index changes remain subject to ordinary metadata comparison. [Initial comparison](automated/local-postgres-index-details.log) · [Retest](automated/local-postgres.log) |
| KAN93-TEST-03 | The catalog should contain every expected check. The harness compared the logical model name for the delivery ledger check to PostgreSQL's truncated identifier. | Compare with the dialect-rendered constraint name. The complete schema inventory and PG-14 passed. [Initial run](automated/local-postgres-names-initial.log) · [Retest](automated/local-postgres.log) |

The harness changes preserve the canonical schema. The observed index difference
did not justify a new migration.
