# KAN-93 database verification

On **9 December 2026**, all 15 PostgreSQL acceptance cases passed on the
authorized Supabase test project. PostgreSQL 17.12 reached the single Alembic
head `19a01e000005` over the Session pooler. A scoped ACL remediation removed
16 creator-specific grants before migration. The original blocker and all
retest results are preserved. [Environment](environment.md) · [Privilege audit](default-privilege-remediation.md)

| Verification | Result | Evidence |
| --- | --- | --- |
| Disposable SQLite | **769 passed**, with zero failures, errors or skips. All 769 KAN-92 test IDs were retained. | [Console](automated/sqlite-regression.log) · [JUnit](automated/sqlite-regression.xml) · [Test IDs](automated/sqlite-test-ids.txt) |
| Disposable PostgreSQL 17.12 | **PG-01–PG-15 passed**. Both fresh and previous Build 4 migrations reached `19a01e000005`. | [Console](automated/local-postgres.log) · [JUnit](automated/local-postgres/junit.xml) · [Schema inventory](automated/local-postgres/schema-inventory.json) |
| Supabase PostgreSQL 17.12 | **PG-01–PG-12 passed in the first migration run. PG-13–PG-15 passed in the targeted retest** on the same synthetic fixture. The repeat upgrade preserved the schema. The catalog showed 14 matching model tables and denied both API roles every tested privilege. | [First run log](automated/supabase-live/console.log) · [Retest log](automated/supabase-live/retest-console.log) · [Final results and provenance](automated/supabase-live/run-metadata.json) · [Schema inventory](automated/supabase-live/results/schema-inventory.json) |
| Live browser evidence | Chromium captured the synthetic account, schedule and Dashboard after the database checks. | [Database health](evidence/supabase-session/database-health.png) · [Account preferences](evidence/supabase-live/account-preferences.png) · [Expense schedule](evidence/supabase-live/expense-schedule.png) · [Dashboard](evidence/supabase-live/dashboard.png) |
| Historical Supabase blockers | Direct lacked an IPv6 route. The first Session pooler check connected but stopped before migration on the `postgres` defaults. | [Direct network observations](automated/supabase-network.log) · [Session pooler blocker](automated/supabase-session/preflight-access-review/report.json) · [Defects and retests](defects.md) |
| Disposable PostgreSQL browser evidence | Chromium captured the same three views on loopback PostgreSQL during the earlier local run. | [Account preferences](evidence/local-postgres/account-preferences.png) · [Expense schedule](evidence/local-postgres/expense-schedule.png) · [Dashboard](evidence/local-postgres/dashboard.png) |

[Test cases](test-cases.csv) · [Actual results](test-results.csv) · [Execution](test-execution.md) · [Migration review](migration-verification.md) · [Schema review](schema-validation.md) · [Persistence review](persistence-verification.md) · [Security review](security-verification.md) · [Reproduction](reproduction.md)

[KAN-95 and KAN-97 setup](team-setup.md) · [KAN-94 handoff](kan-94-handoff.md) · [PR and Jira drafts](review-drafts.md)
