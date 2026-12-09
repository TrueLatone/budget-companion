# KAN-93 database verification

Run date **9 December 2026**, Vietnam time. The Session pooler restored live
Supabase connectivity over IPv4. Flask and database health passed, but KAN-93
remains open because default table grants would expose newly migrated tables
to the `anon` and `authenticated` roles. [Environment and access check](environment.md)

| Verification | Result | Evidence |
| --- | --- | --- |
| Disposable SQLite | **769 passed**, with zero failures, errors or skips. All 769 KAN-92 test IDs were retained. | [Console](automated/sqlite-regression.log) · [JUnit](automated/sqlite-regression.xml) · [Test IDs](automated/sqlite-test-ids.txt) |
| Disposable PostgreSQL 17.12 | **PG-01–PG-15 passed**. Fresh migrations, a repeated upgrade, model comparison and a separate previous Build 4 upgrade reached `19a01e000005`. | [Console](automated/local-postgres.log) · [JUnit](automated/local-postgres/junit.xml) · [Schema inventory](automated/local-postgres/schema-inventory.json) · [Migration verification](migration-verification.md) |
| Actual Supabase Session pooler, PostgreSQL 17.12 | **PG-01 passed. PG-02 blocked** at the default-grant check. PG-03–PG-15 were not run. The database had no application tables or Alembic revision, and the retest made zero writes. | [Access and schema preflight](automated/supabase-session/preflight-access-review/report.json) · [Flask health](automated/supabase-session/health-report.json) · [Live health screenshot](evidence/supabase-session/database-health.png) |
| Historical Supabase Direct attempt | The previous IPv6-only endpoint was unreachable. | [Sanitized probe](automated/supabase/report.json) · [Network observations](automated/supabase-network.log) |
| Disposable PostgreSQL visual evidence | Chromium captured these three screens with synthetic data on loopback PostgreSQL. | [Account preferences](evidence/local-postgres/account-preferences.png) · [Expense schedule](evidence/local-postgres/expense-schedule.png) · [Dashboard](evidence/local-postgres/dashboard.png) |

[Test cases](test-cases.csv) · [Actual results](test-results.csv) · [Execution](test-execution.md) · [Defects and retests](defects.md) · [Original execution metadata](automated/run-metadata.json) · [Session pooler retest metadata](automated/supabase-session/run-metadata.json)

[Schema review](schema-validation.md) · [Persistence review](persistence-verification.md) · [Security review and Dashboard captures](security-verification.md) · [Reproduction](reproduction.md)

[KAN-95 and KAN-97 setup](team-setup.md) · [KAN-94 handoff](kan-94-handoff.md) · [PR and Jira drafts](review-drafts.md)
