# KAN-97: Expense Transactions & Concurrency Verification on PostgreSQL

- **Jira Ticket:** KAN-97
- **Component:** `expense-and-checkin`
- **Database Engine:** PostgreSQL Server 18 (`127.0.0.1:5432`, Alembic revision `19a01e000005`)
- **Driver:** `psycopg` (SQLAlchemy `postgresql+psycopg://`)
- **Tester:** Phan Nguyễn Tuấn Anh
- **Date:** 2026-12-10

---

## 1. Verification Scope & Results

1. **Migration Compatibility (`19a01e000005`):**
   - Executed `flask db upgrade` from empty PostgreSQL database to `19a01e000005 (head)` without errors.
2. **Full Expense Regression Suite on PostgreSQL (`111/111 PASSED`):**
   - Enabled `TEST_DATABASE_URL` in `tests/conftest.py` (preserving default `sqlite://` when unset).
   - Ran `tests/test_expenses.py` and `tests/test_expense_presentation.py` directly against PostgreSQL 18.
3. **Dedicated PostgreSQL Concurrency, Duplicate, Rollback & Integrity Tests (`4/4 PASSED`):**
   - Added `tests/test_expense_postgres_concurrency.py` using unique `kan97-<run-id>` synthetic accounts and independent PostgreSQL sessions:
     - `test_kan97_postgres_concurrent_checkin_retries_share_one_record`: 2 concurrent threads with `Barrier(2)` and identical `idempotency_key` produce exactly 1 `ExpenseRecord` and `RECORDED` status.
     - `test_kan97_postgres_concurrent_actual_vs_no_expense_preserves_integrity`: concurrent `actual` vs `no_expense` check-ins serialize cleanly without leaving `NO_EXPENSE` with linked records.
     - `test_kan97_postgres_duplicate_rollback_and_dashboard_consistency`: verifies `ExpenseConflict` + rollback on conflicting retry payload, Dashboard `spent` synchronization, and rollback to `PENDING` / `UNRECORDED` after deleting the last planned record.
     - `test_kan97_postgres_check_constraints_enforced`: verifies PostgreSQL enforces `CHECK (amount > 0)` with `IntegrityError` and clean session rollback.

---

## 2. How to Reproduce Locally

```powershell
$env:TEST_DATABASE_URL="postgresql+psycopg://<user>:<password>@127.0.0.1:5432/<test_db>"
.\.venv\Scripts\python.exe -m pytest tests/test_expenses.py tests/test_expense_presentation.py tests/test_expense_postgres_concurrency.py -v
```

---

## 3. Evidence

- [PostgreSQL Pytest Execution Log (115 passed)](automated/pytest-expenses-postgres.log)
- [PostgreSQL Concurrency Test Suite](../../../../tests/test_expense_postgres_concurrency.py)
