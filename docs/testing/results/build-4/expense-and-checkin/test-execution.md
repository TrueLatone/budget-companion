# Test execution report (Build 4)

| Run detail | Value |
| --- | --- |
| Component | expense-and-checkin |
| Testing scope | Functional, UI, Localization, History Search/Filter, and Regression Testing for Build 4 (UC11–UC21, Integration) |
| Build version | Build 4 |
| Tested commit SHA | 463df55 (branch `feature/KAN-84-build4-expense-final`) |
| Tester | Phan Nguyễn Tuấn Anh |
| Execution date and timezone | 2026-12-04 (UTC+7) |
| Operating system | Windows 11 Pro 64-bit |
| Browser and version | Google Chrome 131.0 / Microsoft Edge 131.0 |
| Database and environment | SQLite in-memory (Automated tests) / SQLite local (`19a01e000004`) |
| Tested Use Case IDs | UC11, UC12, UC13, UC14, UC15, UC16, UC17, UC18, UC19, UC20, UC21, INT |

## Automated execution commands

```bash
# Full test suite execution for Expense module (109 passed)
.venv\Scripts\python.exe -m pytest tests/test_expenses.py tests/test_expense_presentation.py -v
```

## Result counts

| Outcome | Count | Percentage |
| --- | ---: | ---: |
| Total test cases | 64 | 100.0% |
| PASS | 64 | 100.0% |
| FAIL | 0 | 0.0% |
| BLOCKED | 0 | 0.0% |
| SKIPPED | 0 | 0.0% |
| NOT RUN | 0 | 0.0% |

## Identified defects

- **No open defects.**
- **Retested & Closed:** Defect **B005** (Missing Day / Month / Year view switcher on `expenses.html` header) was fixed in KAN-84 (`83b06ce`) and verified PASS in `TC-UC13-UI02`.

## Evidence links

- [Automated pytest execution log](automated/pytest-expenses.log)
- [Defect log (B005 Closed)](defects.md)
- [Test cases CSV](test-cases.csv)
- [Test results CSV](test-results.csv)


## PostgreSQL verification addendum (KAN-97)

| Run detail | Value |
| --- | --- |
| Ticket | KAN-97 (Expense transactions and concurrency on PostgreSQL) |
| Database and environment | PostgreSQL 18.6, `budget_companion_test`, isolated schema `kan97_rehearsal` |
| Alembic revision | `19a01e000005` (head) |
| Tested commit SHA | `e057079` (base) plus the KAN-97 completion working tree |
| Execution date and timezone | 2026-12-10 (UTC+7) |
| Schema source | Alembic migrations (`TEST_SCHEMA_MODE=migrated`, no `create_all`) |

### Automated execution commands

```bash
flask db upgrade        # empty schema -> 19a01e000005
flask db check          # No new upgrade operations detected

pytest tests/test_expenses.py tests/test_expense_presentation.py        tests/test_expense_postgres_concurrency.py tests/test_dashboard.py -v

pytest tests/test_schema_constraints.py -k metadata -v
pytest tests/test_schema_constraints.py -k migrations -v
pytest tests/test_migrations.py -v
```

### KAN-97 result counts

| Suite | Outcome |
| --- | --- |
| Expense regression + concurrency (migrated schema) | 169 passed, 0 failed, 0 skipped |
| Schema constraints (metadata path) | 48 passed |
| Schema constraints (migrated path) | 48 passed |
| Migration round-trip (`test_migrations.py`) | 5 passed |
| Migration rehearsal + `flask db check` | PASS (head `19a01e000005`, no drift) |

### KAN-97 evidence links

- [Alembic upgrade rehearsal log](automated/alembic-upgrade-postgres.log)
- [Expense regression + concurrency log](automated/pytest-expenses-postgres.log)
- [Schema constraint + migration log](automated/pytest-schema-and-migrations-postgres.log)
- [KAN-97 verification report](kan-97-postgres-verification.md)
- [KAN-97 test cases and results](test-cases.csv) / [results](test-results.csv)
