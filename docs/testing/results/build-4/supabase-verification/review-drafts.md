# KAN-93 review drafts

## Suggested commits

- `test(KAN-93): isolate regression tests and add PostgreSQL acceptance harness`
- `docs(KAN-93): record database verification and team handoffs`
- `test(KAN-93): check Supabase API grants and migration replay`
- `docs(KAN-93): record live Session pooler retest and migration blocker`

## Pull request draft

**KAN-93: Validate PostgreSQL migrations and prepare Supabase verification**

Base `main` · Head `feature/KAN-93-supabase-verification`

Adds an explicit PostgreSQL harness with read-only remote preflight, local and
live result separation, TLS checks and narrowly scoped synthetic workflows.
Ordinary pytest uses disposable databases. The branch records migration and
workflow evidence without changing the canonical migration head.

The SQLite regression passed 769 tests. Disposable PostgreSQL 17.12 passed
PG-01–PG-15 and the fresh and previous Build 4 migration checks at `19a01e000005`.

The Session pooler restored IPv4 connectivity. Live PG-01 passed on Supabase
PostgreSQL 17.12 with verified TLS to the pooler. The database contains none
of the application's tables and has no Alembic revision. Default API table
grants block live migration and downstream workflow tests. See the
[KAN-93 evidence](README.md) and [deployment handoff](kan-94-handoff.md).
[Jira](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-93)

## Jira progress comment draft

KAN-93 verification tooling and the team handoffs are prepared. The full
disposable regression passed 769 tests, retaining every baseline ID. The
disposable PostgreSQL 17.12 run passed all 15 PG cases at `19a01e000005`.
The Session pooler now passes live PG-01 against PostgreSQL 17.12 with the
provider CA. The authorized database is empty. Default CRUD grants to both API
roles block PG-02 and the dependent workflow cases. KAN-93 remains open and
the live retest has made zero writes.
