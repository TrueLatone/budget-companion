# Live Supabase staging verification · 13 December 2026

**Ready for Render database configuration.** Hosted deployment and smoke are separate.

The staging project reference differs from the reference in the historical KAN-93 live evidence. The owner authenticated over the Session pooler with hostname and CA verification. TLS 1.3 was verified on both legs. The operator confirmed SSL enforcement on, Data API off, Session pool size 15, and maximum client connections 200 in the staging Dashboard. The earlier unauthenticated REST request returned HTTP 401 for a missing key and was inconclusive on its own.

The first attempt stopped because the two entered role passwords matched. The check ran before the provision call, and the journal records zero writes on that attempt. The owner reported 44 explicit default ACL entries for postgres. PostgreSQL applies creator-specific defaults, so this run inspected bc_migrator separately. [PostgreSQL default privilege rules](https://www.postgresql.org/docs/current/sql-alterdefaultprivileges.html)

| Gate | Observed state |
| --- | --- |
| Live roles before retry | 0 matching roles |
| Explicit bc_migrator defaults before and immediately after role provisioning | 0 / 0 |
| Role provisioning | Created both dedicated staging roles with SCRAM password verifiers |
| Alembic head and check | 19a01e000005 · passed |
| Application tables, constraints and indexes including backing indexes | 14 · 74 · 41 |
| Runtime grants | Runtime DML verified in a rolled-back probe. Alembic read and schema creation denied. |
| Pool capacity | 4 distinct overlapping runtime backends passed. PostgreSQL maximum 60, reserved 3, available before probe 45. |
| WSGI database connection | passed with staging runtime |
| Latest state | ready for render |

[Sanitized verification record](verification.json) · [Published staging procedure](../render-staging-handoff.md) · [Role audit before provisioning](role-audit-before-provisioning.json) · [Role audit after provisioning](role-audit-after-provisioning.json) · [Live 14-table inventory](catalog.json)

The [disposable rehearsal](../staging-handoff-verification.md) remains separate from these live results.
