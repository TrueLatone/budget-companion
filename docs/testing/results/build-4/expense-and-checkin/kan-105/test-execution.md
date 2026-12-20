# KAN-105 — PA5 System Test Execution Report (`expense-and-checkin`)

| Run detail | Value |
| --- | --- |
| Jira Ticket | KAN-105 |
| Component | `expense-and-checkin` (UC11–UC21 & cross-module integration) |
| Build version | Build 4 (post KAN-98) |
| Tested branch / commit SHA | `feature/KAN-98-data-consistency` @ `b10a781` |
| Tester | Phan Nguyễn Tuấn Anh |
| Execution date | 2026-12-20 (UTC+7) |
| Operating system | Windows 11 Pro 64-bit |
| Python / Pytest | Python 3.14.0, pytest 9.2.0 |
| Database | SQLite in-memory (regression), PostgreSQL 18 (verified in KAN-97) |

## Automated Execution Commands

```powershell
# Expense regression + presentation suite with branch coverage & JUnit XML
.\.venv\Scripts\python.exe -m coverage run --branch --source=app/modules/expenses -m pytest tests/test_expenses.py tests/test_expense_presentation.py -v --junitxml=docs/testing/results/build-4/kan-105/automated/pytest-expenses-kan105.xml
.\.venv\Scripts\python.exe -m coverage report
```

## Test Results Summary

- **Automated Expense Pytest Suite:** **111 passed, 0 failed** (42.46s) — including KAN-98 tests:
  - `tests/test_expenses.py::test_history_separates_range_actual_from_all_task_actual` (PASS)
  - `tests/test_expenses.py::test_history_records_are_newest_first` (PASS)
- **Code Coverage (`app/modules/expenses`):**
  - **Combined Statement + Branch Coverage:** **86%** (`1253 Stmts`, `130 Miss`, `394 Branch`, `68 BrPart`) — exceeds PA5 ≥80% target.
  - Breakdown: `duplicates.py` 96%, `services.py` 89%, `routes.py` 85%, `scheduling.py` 85%, `presentation.py` 84%, `validators.py` 83%.
- **Cypress E2E Specs (`PA04-BudgetCompanion-Cypress/cypress/e2e/` — 45 scenarios total, 5 per UC for UC13–UC21):**
  - `expense-plan-views.cy.js`: 3 scenarios (UC13)
  - `expense-workflows.cy.js`: 6 scenarios (UC14: 1, UC15/16: 2, UC17: 1, UC18: 1, UC19: 1)
  - `uc13-uc14-views-and-dues.cy.js`: 6 scenarios (UC13: 2, UC14: 4)
  - `uc15-uc16-checkin-and-record.cy.js`: 8 scenarios (UC15: 5, UC16: 3)
  - `uc17-uc18-no-expense-and-unexpected.cy.js`: 8 scenarios (UC17: 4, UC18: 4)
  - `uc19-history-search-kan98.cy.js`: 4 scenarios (UC19: 4, incl. KAN-98 scope clarity)
  - `uc20-uc21-edit-and-delete.cy.js`: 10 scenarios (UC20: 5, UC21: 5)
  - **Execution note:** All 45 scenarios are authored and ready; run live against `http://127.0.0.1:5000` with seeded `BC_TEST_*` environment variables via `npm run cy:run`.

## Cross-Module Build 4 Consolidation

| Module / Workspace | Total | PASS | FAIL | BLOCKED | NOT RUN |
| --- | ---: | ---: | ---: | ---: | ---: |
| `account-and-period` | 75 | 72 | 2 | 1 | 0 |
| `budget-planning` | 60 | 60 | 0 | 0 | 0 |
| `expense-and-checkin` | 73 | 73 | 0 | 0 | 0 |
| `supabase-verification` | 63 | 31 | 1 | 2 | 29 |
| `KAN-105 pytest` (Expense, post-KAN-98) | 111 | 111 | 0 | 0 | 0 |

## Defects Summary

See [defects.md](defects.md). All Build 3 and Build 4 defects identified for `expense-and-checkin` (`B001`–`B005`, `KAN98-D01`, `KAN98-D02`) are **Closed**.

## Evidence Links

- [Pytest Log (111 passed)](automated/pytest-expenses-kan105.log)
- [JUnit XML](automated/pytest-expenses-kan105.xml)
- [Coverage Export (Statement + Branch: 86%)](automated/coverage-expenses-unit.txt)
- [Defect Log](defects.md)
