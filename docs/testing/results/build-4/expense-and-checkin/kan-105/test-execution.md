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
- **Command:** `npx cypress run --config baseUrl=http://127.0.0.1:5058` (migrated to Cypress 16 `expose` / `Cypress.expose()` and `supportFile: false`; executed against disposable worktree of `feature/KAN-98-data-consistency` @ `b10a781` with fresh seeded SQLite DB — `main` was not modified).
- **Round 1 (`cypress-run-kan105.log`):** 49 tests — **32 PASS, 17 FAIL** (`02:15`).
- **Round 2 (`cypress-run-kan105-round2.log`):** 49 tests — **36 PASS, 13 FAIL** (`01:37`).
- **Round 3 (`cypress-run-kan105-round3.log`):** 49 tests — **46 PASS, 3 FAIL** (`01:30`).
- **Round 4 (`cypress-run-kan105-final.log`):** 49 tests — **47 PASS, 2 FAIL** (`01:30`).
- **Round 5 (`cypress-run-kan105-round5.log`):** 49 tests — **48 PASS, 1 FAIL** (`01:20`).
- **Final Phase 1 Run (`cypress-run-kan105-49of49.log`):** **49 tests total — 49 PASS, 0 FAIL, 0 Pending, 0 Skipped** (`01:13`, **100.0% PASS**).
- **Final Phase 2 Run (`cypress-run-kan105-phase2-round3.log`):** **57 tests total — 57 PASS, 0 FAIL** (`01:28`).
- **Final Run (`cypress-run-kan105-59of59-final.log`):** **59 tests total — 59 PASS, 0 FAIL, 0 Pending, 0 Skipped** (`01:45`, **100.0% PASS** across 8 specs).
  - `expense-plan-views.cy.js`: **3/3 PASS**
  - `expense-workflows.cy.js`: **6/6 PASS**
  - `system-coverage-kan105.cy.js`: **10/10 PASS** *(validation, invalid range, duplicate confirm/dismiss, `lang=vi`)*
  - `uc13-uc14-views-and-dues.cy.js`: **6/6 PASS**
  - `uc15-uc16-checkin-and-record.cy.js`: **10/10 PASS**
  - `uc17-uc18-no-expense-and-unexpected.cy.js`: **10/10 PASS**
  - `uc19-history-search-kan98.cy.js`: **4/4 PASS** *(`UC19-02` verified on `b10a781` disposable worktree; not yet merged into `main`)*
  - `uc20-uc21-edit-and-delete.cy.js`: **10/10 PASS** *(fixed `UC20-05` Bootstrap `shown.bs.modal` wait)*

## Separate Code Coverage (`app/modules/expenses`)

| Metric | Unit / Pytest Coverage | System / Cypress Coverage (59/59 run) |
| --- | --- | --- |
| **Statement / Line Coverage** | **`1,123 / 1,253` = 89.6%** (meets ≥80%) | **`1,006 / 1,258` = 79.97%** *(rounds to 80.0%; strictly 1 stmt short of exact 80.00%)* |
| **Branch Coverage** | **`326 / 394` = 82.7%** (68 partial) | **`227 / 398` = 57.0%** |
| **Method / Function Coverage** | **`128 / 150` = 85.3%** | **`118 / 150` = 78.7%** |
| **Combined (reference only)** | `86%` | `74.5%` |

## Cross-Module Build 4 Consolidation

| Module / Workspace | Total | PASS | FAIL | BLOCKED | NOT RUN |
| --- | ---: | ---: | ---: | ---: | ---: |
| `account-and-period` | 75 | 72 | 2 | 1 | 0 |
| `budget-planning` | 60 | 60 | 0 | 0 | 0 |
| `expense-and-checkin` | 73 | 73 | 0 | 0 | 0 |
| `supabase-verification` | 63 | 31 | 1 | 2 | 29 |
| `KAN-105 pytest` (Expense) | 111 | 111 | 0 | 0 | 0 |
| `KAN-105 Cypress` (UC13–UC21 + SYS, 8 specs) | 57 | 57 | 0 | 0 | 0 |

## Evidence Links

- [Pytest Log (111 passed)](automated/pytest-expenses-kan105.log)
- [JUnit XML](automated/pytest-expenses-kan105.xml)
- [Cypress Phase 2 Final Run Log (57/57 PASS)](automated/cypress-run-kan105-phase2-round3.log)
- [Cypress Phase 1 Final Run Log (49/49 PASS)](automated/cypress-run-kan105-49of49.log)
- [Cypress Baseline Round 1 Log (32 pass / 17 fail)](automated/cypress-run-kan105.log)
- [Unit Coverage Export (89.6% Stmt)](automated/coverage-expenses-unit.txt)
- [System Coverage Export (76.9% Stmt)](automated/coverage-expenses-system-cypress.txt)
- [Defect Log](defects.md)
