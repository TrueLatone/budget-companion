# KAN-105 — PA5 System Test Execution Report (`expense-and-checkin`)

| Run detail | Value |
| --- | --- |
| Jira Ticket | KAN-105 |
| Component | `expense-and-checkin` (UC11–UC21 & cross-module integration) |
| Build version | Build 4 (repo branch `test/KAN-105-expense-system-report` based on `origin/main`) |
| Tester | Phan Nguyễn Tuấn Anh |
| Execution date | 2026-12-20 (UTC+7) |
| Operating system | Windows 11 Pro 64-bit |
| Python / Pytest / Cypress | Python 3.14.0, pytest 9.2.0, Cypress 16.4.0 |
| Database | SQLite in-memory (pytest), disposable SQLite `cypress_kan105.sqlite` (Cypress on port 5055), PostgreSQL 18 (KAN-97) |

## Automated Execution Summary

### 1. Pytest Regression Suite (`app/modules/expenses`)
- **Command:** `.\.venv\Scripts\python.exe -m coverage run --branch --source=app/modules/expenses -m pytest tests/test_expenses.py tests/test_expense_presentation.py -v --junitxml=docs/testing/results/build-4/expense-and-checkin/kan-105/automated/pytest-expenses-kan105.xml`
- **Result:** **111 passed, 0 failed** (`42.46s`).

### 2. Cypress E2E Execution (`PA04-BudgetCompanion-Cypress/cypress/e2e/`)
- **Command:** `npx cypress run --config baseUrl=http://127.0.0.1:5055` (migrated to Cypress 16 `expose` / `Cypress.expose()` and `supportFile: false`)
- **Result:** **49 tests total — 32 PASS, 17 FAIL, 0 Pending, 0 Skipped** (`02:15`).
  - `expense-plan-views.cy.js`: **3/3 PASS**
  - `expense-workflows.cy.js`: **1/6 PASS, 5 FAIL** (test selector issues: multiple modals/rows + non-visible collapsed `<details>` row)
  - `uc13-uc14-views-and-dues.cy.js`: **5/6 PASS, 1 FAIL** (header link obscured during click)
  - `uc15-uc16-checkin-and-record.cy.js`: **5/10 PASS, 5 FAIL** (multiple modals in DOM; selector scoping to `.modal.show` needed)
  - `uc17-uc18-no-expense-and-unexpected.cy.js`: **7/10 PASS, 3 FAIL** (`Tasks assigned in range` requires KAN-98 branch `b10a781` merged into `main`)
  - `uc19-history-search-kan98.cy.js`: **3/4 PASS, 1 FAIL** (`Tasks assigned in range & check-in status` requires KAN-98 branch `b10a781` merged into `main`)
  - `uc20-uc21-edit-and-delete.cy.js`: **8/10 PASS, 2 FAIL** (missing PLANNED row after filter; Bootstrap modal close timing)

## Separate Code Coverage (`app/modules/expenses`)

| Metric | Unit / Pytest Coverage | System / Cypress Coverage |
| --- | --- | --- |
| **Statement / Line Coverage** | **`1,123 / 1,253` = 89.6%** (meets ≥80%) | **Not flushed** (killed daemon before `coverage.py` wrote `.coverage_cypress_5055`) |
| **Branch Coverage** | **`326 / 394` = 82.7%** (68 partial) | **Not flushed** |
| **Method / Function Coverage** | **`128 / 150` = 85.3%** | **Not flushed** |
| **Combined (reference only)** | `86%` | — |

## Cross-Module Build 4 Consolidation

| Module / Workspace | Total | PASS | FAIL | BLOCKED | NOT RUN |
| --- | ---: | ---: | ---: | ---: | ---: |
| `account-and-period` | 75 | 72 | 2 | 1 | 0 |
| `budget-planning` | 60 | 60 | 0 | 0 | 0 |
| `expense-and-checkin` | 73 | 73 | 0 | 0 | 0 |
| `supabase-verification` | 63 | 31 | 1 | 2 | 29 |
| `KAN-105 pytest` (Expense) | 111 | 111 | 0 | 0 | 0 |
| `KAN-105 Cypress` (UC13–UC21, 7 specs) | 49 | 32 | 17 | 0 | 0 |

## Evidence Links

- [Pytest Log (111 passed)](automated/pytest-expenses-kan105.log)
- [JUnit XML](automated/pytest-expenses-kan105.xml)
- [Cypress Live Run Log (32 pass / 17 fail)](automated/cypress-run-kan105.log)
- [Coverage Export](automated/coverage-expenses-unit.txt)
- [Defect Log](defects.md)
