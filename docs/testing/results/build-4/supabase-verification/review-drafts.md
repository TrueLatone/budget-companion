# KAN-93 review drafts

## Pull request draft

**KAN-93: Configure Supabase PostgreSQL and Validate Database Migrations**

Base `main` · Head `feature/KAN-93-supabase-verification`

This PR isolates ordinary pytest from local dotenv configuration and adds a
PostgreSQL acceptance harness, migration and schema checks, and team handoffs.
The application code and canonical migrations match the merged KAN-92 baseline.

On the authorized Supabase test project, the Session pooler restored IPv4
connectivity. The client verified the server certificate and hostname with
Supabase's CA. The original preflight found real SQL grants for future tables
created by `postgres` in `public`. The project owner confirmed both API
exposure settings were already off. The scoped remediation removed 16 grants
to `anon` and `authenticated` and preserved the remaining ACLs, including
`supabase_admin` defaults. The post-migration audit verified 240 denials.
[Privilege audit and readback](default-privilege-remediation.md)

- PostgreSQL 17.12 reached the single Alembic head `19a01e000005`. All 14
  application tables matched the models and the repeat upgrade kept the same schema.
- PG-01 through PG-15 passed on Supabase across the initial execution and
  scoped retest. The records preserve the original preflight blocker and the
  browser timeout separately. Disposable PostgreSQL also passed all 15 cases.
- The isolated SQLite regression passed all 769 retained test IDs. Reminder
  claim verification used mocked SMTP. KAN-94 owns deployment, production
  TLS review, scheduler activation and the external inbox check.

[Jira KAN-93](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-93) · [Verification evidence](README.md) · [Deployment handoff](kan-94-handoff.md)

## Jira completion comment draft

KAN-93 verification is complete on the authorized Supabase test project.
PostgreSQL 17.12 passed PG-01 through PG-15 over the Session pooler. Verified
client TLS, the single Alembic head `19a01e000005`, 14 matching application
tables, repeat upgrade, persistence after restart, constraint rollback and
the one-purchase result for a shared retry key. Removed 16 creator-specific
default grants and confirmed both API roles have zero effective privileges on
the migrated tables. The isolated regression passed all 769 retained tests.
The evidence includes the original blockers and retests. KAN-95 and KAN-97
have scoped synthetic-fixture instructions. KAN-94 retains the deployment,
pooler backend TLS review, scheduler and external email checks.
