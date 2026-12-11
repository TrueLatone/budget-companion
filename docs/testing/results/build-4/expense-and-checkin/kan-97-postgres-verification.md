# KAN-97: Expense Transactions & Concurrency Verification on PostgreSQL

- **Jira Ticket:** KAN-97
- **Component:** `expense-and-checkin`
- **Database Engine:** PostgreSQL **18.6** (`127.0.0.1:5432`), database `budget_companion_test`
- **Isolated schema:** `kan97_rehearsal` (migration/suite) · `kan97_constraints_meta`, `kan97_constraints_mig`, `kan97_migrations` (constraint/migration runs)
- **Alembic revision:** `19a01e000005` (head)
- **Driver:** `psycopg` (SQLAlchemy `postgresql+psycopg://`)
- **Tester:** Phan Nguyễn Tuấn Anh
- **Date:** 2026-12-10 (UTC+7)
- **Base commit:** `e057079` (evidence generated from the working tree containing this KAN-97 completion)
- **Operating system:** Windows 11

> The `public` schema of `budget_companion_test` and all other databases were left
> untouched. Every destructive operation is confined to the isolated `kan97_*`
> schemas and is additionally guarded by `tests/conftest.py` (a PostgreSQL target
> must name a database containing `test`, or set `ALLOW_NON_TEST_DATABASE=1`).

---

## 1. What this completion adds

| Area | Change |
| --- | --- |
| Migration parity | `app/models/expense_category.py` now compiles `lower(trim(category_name))` per dialect (`TRIM(BOTH FROM ...)` on PostgreSQL, `trim(...)` on SQLite) so `flask db check` is clean on both engines. |
| Migrated-schema testing | `tests/conftest.py` supports `TEST_SCHEMA_MODE=migrated`: run `alembic upgrade` once, then `TRUNCATE` application tables per test instead of `drop_all()/create_all()`. |
| Safety | `tests/conftest.py` refuses to reset a PostgreSQL database whose name does not contain `test`. |
| Concurrency tests | `tests/test_expense_postgres_concurrency.py` now has **7** tests: 3-iteration race loops, deterministic conflict/correction paths, and a concurrent **edit vs delete** scenario. |
| PostgreSQL-capable suites | `tests/test_schema_constraints.py` honors `TEST_DATABASE_URL`; `tests/test_migrations.py` honors `TEST_MIGRATION_DATABASE_URL` and uses dialect-neutral index introspection. |

---

## 2. Environment identity (captured in the logs)

```text
server:   PostgreSQL 18.6 on x86_64-windows, compiled by msvc-19.44.35228, 64-bit
database: budget_companion_test
schema:   kan97_rehearsal
revision: 19a01e000005 (head)
```

Two independent PostgreSQL schemas are used so the migration rehearsal starts from
an actually empty schema (`pre-upgrade tables: 0`).

---

## 3. Migration rehearsal (empty → head)

Executed `flask db upgrade` against an empty schema. Full chain applied:

```text
INFO  [alembic.runtime.migration] Running upgrade  -> de12e989405f
INFO  [alembic.runtime.migration] Running upgrade de12e989405f -> 19a01e000001
INFO  [alembic.runtime.migration] Running upgrade 19a01e000001 -> 19a01e000002
INFO  [alembic.runtime.migration] Running upgrade 19a01e000002 -> 19a01e000003
INFO  [alembic.runtime.migration] Running upgrade 19a01e000003 -> 19a01e000004
INFO  [alembic.runtime.migration] Running upgrade 19a01e000004 -> 19a01e000005
INFO  [alembic.runtime.migration] Will assume transactional DDL.
19a01e000005 (head)
```

`flask db check` (model ↔ migrated schema):

```text
No new upgrade operations detected.
```

Post-upgrade: **15 tables** (14 application tables + `alembic_version`), and the
PostgreSQL index definitions match the model:

```text
uq_expense_categories_owned_name   => (user_id, lower(TRIM(BOTH FROM category_name))) WHERE (user_id IS NOT NULL)
uq_expense_categories_builtin_name => (lower(TRIM(BOTH FROM category_name)))          WHERE (user_id IS NULL)
uq_budget_plans_confirmed_month    => (budget_month_id)                               WHERE ((status)::text = 'CONFIRMED'::text)
```

Evidence: [`automated/alembic-upgrade-postgres.log`](automated/alembic-upgrade-postgres.log)

---

## 4. Compatibility review ("fix compatibility issues")

**Issue found and fixed.** `flask db check` originally failed on PostgreSQL with:

```text
Detected changed index 'uq_expense_categories_builtin_name': expression #1
'lower(TRIM(BOTH FROM category_name))' to 'lower(trim(category_name))'
```

PostgreSQL normalizes `trim(...)` to `TRIM(BOTH FROM ...)` in stored index
expressions, while SQLite rejects that syntax. The model used generic
`func.lower(func.trim(...))`, so autogenerate reported a permanent, cosmetic drift
on PostgreSQL (and the SQLite-only test suite could never catch it).

**Fix:** `_LowerTrimmedName` in `app/models/expense_category.py` compiles the same
expression per dialect:

- PostgreSQL → `lower(TRIM(BOTH FROM category_name))`
- SQLite → `lower(trim(category_name))`

After the fix: `flask db check` reports **no** drift on PostgreSQL, and SQLite still
creates both expression indexes correctly.

Other dialect-sensitive areas audited, no further defects found:

| Area | PostgreSQL | SQLite | Verdict |
| --- | --- | --- | --- |
| Concurrency serialization | `SELECT ... FOR UPDATE` on `budget_months` | write-lock update trick (`budgets/services.py:52`) | OK |
| Partial unique index on confirmed plan | `postgresql_where` | `sqlite_where` | OK |
| Idempotency uniqueness | unique `(budget_month_id, idempotency_key)` | same | OK |
| Check constraints (`amount > 0`, limits, periods) | enforced | enforced | OK |
| Dialect-specific upsert | `postgresql_insert` | `sqlite_insert` | OK |
| `Uuid` / `BigInteger` / `server_default` | migrated and inserted | migrated and inserted | OK |

---

## 5. Expense regression on the migrated schema

Command (schema comes from Alembic, **not** `create_all`):

```powershell
$env:TEST_DATABASE_URL="postgresql+psycopg://<user>:<password>@127.0.0.1:5432/budget_companion_test?options=-csearch_path%3Dkan97_rehearsal"
$env:TEST_SCHEMA_MODE="migrated"
.\.venv\Scripts\python.exe -m pytest tests/test_expenses.py tests/test_expense_presentation.py `
    tests/test_expense_postgres_concurrency.py tests/test_dashboard.py -v
```

Result: **169 passed** in 139.23 s, 0 failed, 0 skipped.

| File | Purpose |
| --- | --- |
| `tests/test_expenses.py` | Expense Planning (schedule generation/repair), Smart Check-in, replay/retry, edit/delete, summary, HTTP/CSRF |
| `tests/test_expense_presentation.py` | Day/week/month/year navigation boundaries |
| `tests/test_expense_postgres_concurrency.py` | 7 PostgreSQL concurrency/duplicate/rollback/integrity tests |
| `tests/test_dashboard.py` | Dashboard totals, comparisons, localization tied to expense records |

Because `TEST_SCHEMA_MODE=migrated` rebuilds nothing, the suite exercises the exact
schema produced by Alembic `19a01e000005`, including PostgreSQL-only partial
indexes and constraints.

> `tests/test_expenses.py::test_integrated_workflow_on_migrated_schema` intentionally
> creates its own temporary SQLite database to rehearse migrations; all other tests
> in the run use the PostgreSQL migrated schema.

Evidence: [`automated/pytest-expenses-postgres.log`](automated/pytest-expenses-postgres.log)

---

## 6. Dedicated concurrency, duplicate, rollback & integrity tests

All tests use unique `kan97-<run-id>` synthetic accounts and independent
`application.app_context()` sessions (separate PostgreSQL connections). Race tests
repeat **3 iterations** to show stability.

| Test | What it proves |
| --- | --- |
| `test_kan97_postgres_concurrent_checkin_retries_share_one_record` | 2 threads, `Barrier(2)`, identical `idempotency_key` → exactly **1** `ExpenseRecord`, same submission id, status `RECORDED`. |
| `test_kan97_postgres_concurrent_actual_vs_no_expense_preserves_integrity` | Concurrent `actual` vs `no_expense` serialize; at most one conflict; final state is either `RECORDED` + 1 record, or `NO_EXPENSE` + 0 records — never a ghost record. |
| `test_kan97_postgres_no_expense_after_actual_is_rejected` | Deterministic conflict path: `ExpenseConflict` when `NO_EXPENSE` follows committed actual spending. |
| `test_kan97_postgres_actual_can_correct_no_expense` | Intentional correction path: actual spending after `NO_EXPENSE` is allowed and switches the task to `RECORDED`. |
| `test_kan97_postgres_duplicate_rollback_and_dashboard_consistency` | Same key with a different payload → `ExpenseConflict`, record count stays 1 (rollback); dashboard `spent` = 75,000 after 45,000 + 30,000; deleting the last planned record → `PENDING` / `UNRECORDED` and `spent` = 0. |
| `test_kan97_postgres_concurrent_edit_and_delete_keep_ledger_consistent` | Concurrent `update_record` vs `delete_record` on one row; the final ledger is either updated-then-deleted or delete-first (`NotFoundError` for the edit); no orphan record, dashboard `spent` = 0. |
| `test_kan97_postgres_check_constraints_enforced` | PostgreSQL enforces `CHECK (amount > 0)` with `IntegrityError`; `rollback()` leaves 0 rows. |

---

## 7. Schema-constraint and migration tests on PostgreSQL

| Suite | Schema | Result |
| --- | --- | --- |
| `test_schema_constraints.py -k metadata` | `kan97_constraints_meta` (`drop_all` + `create_all`) | **48 passed** |
| `test_schema_constraints.py -k migrations` | `kan97_constraints_mig` (`flask_migrate.upgrade`) | **48 passed** |
| `test_migrations.py` | `kan97_migrations` (empty → upgrade → downgrade → upgrade) | **5 passed** |

These cover the unique `(budget_month_id, idempotency_key)` constraint, category
name normalization, plan/task/limit bounds, foreign-key restrictions, and migration
data preservation / round-trip on PostgreSQL.

Evidence: [`automated/pytest-schema-and-migrations-postgres.log`](automated/pytest-schema-and-migrations-postgres.log)

---

## 8. Traceability to the KAN-97 description

| Requirement | Status | Evidence |
| --- | --- | --- |
| Verify **Expense Planning** on PostgreSQL | PASS | Schedule tests in §5 on migrated schema |
| Verify **Smart Check-in** on PostgreSQL | PASS | Check-in/replay tests in §5 |
| **Duplicate prevention** | PASS | DB unique constraint + `_replay()` payload check + concurrent retry test |
| **Concurrent check-ins** | PASS | §6 tests 1–2, 3 iterations each |
| **Rollback** | PASS | §6 tests 5–6, `IntegrityError` rollback |
| **Data integrity** | PASS | Check constraints, dashboard totals, no ghost records |
| **Compatibility issues fixed** | PASS | §4, `flask db check` clean |
| **Regression evidence** | PASS | 169 passed on migrated schema |
| **Concurrency evidence** | PASS | 7 dedicated tests |

---

## 9. How to reproduce

```powershell
# 1. Isolated, empty schema (bc_test owns budget_companion_test)
psql -h 127.0.0.1 -U bc_test -d budget_companion_test -c "CREATE SCHEMA kan97_rehearsal"

# 2. Migration rehearsal
$env:DATABASE_URL="postgresql+psycopg://<user>:<password>@127.0.0.1:5432/budget_companion_test?options=-csearch_path%3Dkan97_rehearsal"
.\.venv\Scripts\python.exe -m flask db upgrade
.\.venv\Scripts\python.exe -m flask db check

# 3. Expense regression + concurrency on the migrated schema
$env:TEST_DATABASE_URL=$env:DATABASE_URL
$env:TEST_SCHEMA_MODE="migrated"
.\.venv\Scripts\python.exe -m pytest tests/test_expenses.py tests/test_expense_presentation.py `
    tests/test_expense_postgres_concurrency.py tests/test_dashboard.py -v

# 4. Constraint and migration suites (each needs its own empty schema)
$env:TEST_DATABASE_URL="postgresql+psycopg://<user>:<password>@127.0.0.1:5432/budget_companion_test?options=-csearch_path%3Dkan97_constraints_meta"
.\.venv\Scripts\python.exe -m pytest tests/test_schema_constraints.py -k metadata -v
$env:TEST_DATABASE_URL="postgresql+psycopg://<user>:<password>@127.0.0.1:5432/budget_companion_test?options=-csearch_path%3Dkan97_constraints_mig"
.\.venv\Scripts\python.exe -m pytest tests/test_schema_constraints.py -k migrations -v
$env:TEST_MIGRATION_DATABASE_URL="postgresql+psycopg://<user>:<password>@127.0.0.1:5432/budget_companion_test?options=-csearch_path%3Dkan97_migrations"
.\.venv\Scripts\python.exe -m pytest tests/test_migrations.py -v
```

Default SQLite behaviour is unchanged: without `TEST_DATABASE_URL`, the 7
PostgreSQL-only tests are skipped and the rest of the suite runs on SQLite.

---

## 10. Scope and limitations

- Verified against a **local PostgreSQL 18.6** server; remote pooler/TLS settings were
  out of scope for this ticket (see `docs/testing/results/build-4/supabase-verification/team-setup.md`).
- Regression scope is the expense/dashboard/schema/migration set (§5, §7), not all 23
  test modules; unrelated modules were not migrated to PostgreSQL in this ticket.
- `test_integrated_workflow_on_migrated_schema` remains a SQLite migration test by design.
- Evidence logs contain no passwords or connection secrets.
- The rehearsal schemas remain in `budget_companion_test` for inspection; drop them
  with `DROP SCHEMA kan97_rehearsal CASCADE` when no longer needed.

---

## 11. Evidence

- [Alembic upgrade rehearsal log](automated/alembic-upgrade-postgres.log)
- [Expense regression + concurrency log (169 passed)](automated/pytest-expenses-postgres.log)
- [Schema constraint + migration log (48 + 48 + 5 passed)](automated/pytest-schema-and-migrations-postgres.log)
- [PostgreSQL concurrency tests](../../../../../tests/test_expense_postgres_concurrency.py)
- [Test harness (migrated mode + safety guard)](../../../../../tests/conftest.py)
- [Dialect-aware category index fix](../../../../../app/models/expense_category.py)
