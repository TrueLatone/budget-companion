# KAN-93 database verification

Run date **9 December 2026**, Vietnam time. KAN-93 remains open because the
configured Supabase direct endpoint is IPv6-only and this workstation has no
route to it. The disposable database results below are separate from the
Supabase attempt. [Environment and blocker](environment.md)

| Verification | Result | Evidence |
| --- | --- | --- |
| Disposable SQLite | **769 passed**, with zero failures, errors or skips. All 769 KAN-92 test IDs were retained. | [Console](automated/sqlite-regression.log) · [JUnit](automated/sqlite-regression.xml) · [Test IDs](automated/sqlite-test-ids.txt) |
| Disposable PostgreSQL 17.12 | **PG-01–PG-15 passed**. Fresh migrations, a repeated upgrade, model comparison and a separate previous Build 4 upgrade reached `19a01e000005`. | [Console](automated/local-postgres.log) · [JUnit](automated/local-postgres/junit.xml) · [Schema inventory](automated/local-postgres/schema-inventory.json) · [Migration verification](migration-verification.md) |
| Actual Supabase | **PG-01 blocked** before TLS or authentication. PG-02–PG-15 were not run. | [Sanitized probe](automated/supabase/report.json) · [Network observations](automated/supabase-network.log) |
| Visual evidence | Chromium captured three screens against disposable PostgreSQL with synthetic data. Supabase application captures are pending a successful connection. | [Account preferences](evidence/local-postgres/account-preferences.png) · [Expense schedule](evidence/local-postgres/expense-schedule.png) · [Dashboard](evidence/local-postgres/dashboard.png) |

[Test cases](test-cases.csv) · [Actual results](test-results.csv) · [Execution](test-execution.md) · [Defects and retests](defects.md) · [Execution metadata](automated/run-metadata.json)

[Schema review](schema-validation.md) · [Persistence review](persistence-verification.md) · [Security review and Dashboard captures](security-verification.md) · [Reproduction](reproduction.md)

[KAN-95 and KAN-97 setup](team-setup.md) · [KAN-94 handoff](kan-94-handoff.md) · [PR and Jira drafts](review-drafts.md)
