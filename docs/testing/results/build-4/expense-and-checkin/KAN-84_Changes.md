# KAN-84 & KAN-89 — Build 4 Changes & Verification Summary

**Author:** Phan Nguyễn Tuấn Anh  
**Module:** Expense Planning & Smart Check-in (`app/modules/expenses/`)  
**Branch:** `feature/KAN-84-build4-expense-final` (branched from `origin/feature/KAN-85-dashboard-workspace`)  
**Date:** 2026-12-04  

---

## 1. Summary of Code Changes (KAN-84)

| Commit | Description | Files Modified |
| --- | --- | --- |
| `83b06ce` | Add Day/Month/Year view switcher, History search/filter, and VI/EN localization | `app/modules/expenses/routes.py`, `app/templates/pages/expenses.html`, `app/templates/pages/expense_history.html`, `tests/test_expenses.py` |
| `463df55` | Localize Month view obligations and period labels | `app/templates/pages/expenses.html` |
| `fdcf0a9` | Localize weekday, status, schedule, priority, and plan/actual labels for English UI | `app/modules/expenses/routes.py`, `app/templates/pages/expenses.html` |
| `c614ea3` | Read `g.ui_locale` instead of `session` for EN/VI labels | `app/modules/expenses/routes.py` |

### 1.1 Day / Month / Year Navigation (Resolves Defect B005)
- Added Day / Month / Year view switcher buttons in the header `<nav>` of `app/templates/pages/expenses.html`, alongside `Today` and `History`.

### 1.2 Expense History Search & Filtering (Build 4 Scope)
- Updated `history()` in `app/modules/expenses/routes.py` to support:
  - `q`: case-insensitive keyword search across `title`, `note`, and `category_name`.
  - `category_id`: filter by expense category.
  - `record_type`: filter by `PLANNED` or `UNEXPECTED`.
- Updated `app/templates/pages/expense_history.html` with Search, Category, Type inputs, and a Reset button, dynamically recalculating `total` for the filtered records.

### 1.3 VI / EN Localization Consistency
- Updated `_is_en()` in `app/modules/expenses/routes.py` to read `getattr(g, "ui_locale", "vi") == "en"` so weekday headers, task status badges, schedule tags, and priority labels switch accurately with the EN/VI toggle.
- Localized all remaining hardcoded Vietnamese/English strings in `app/templates/pages/expenses.html` (Month view, Year view, Transactions & Unexpected Expenses card, calendar aria-labels) and `app/templates/pages/expense_history.html`.

---

## 2. System Tests & Evidence (KAN-89)

- **Automated Tests:** `.venv\Scripts\python.exe -m pytest tests/test_expenses.py tests/test_expense_presentation.py -v` → **109 passed, 0 failed** (including 2 new Build 4 tests: `test_expenses_header_includes_day_month_year_view_switcher` and `test_history_search_and_filter_by_keyword_category_and_type`).
- **Manual & System Test Cases:** **64/64 PASS (100%)**, `0 FAIL`, `0 NOT RUN`.
- **Defect B005:** Retested `TC-UC13-UI02` on Build 4 and confirmed **Closed**.
- **Repository Evidence (`docs/testing/results/build-4/expense-and-checkin/`):**
  - `test-cases.csv` (64 cases)
  - `test-results.csv` (64 PASS)
  - `test-execution.md`
  - `defects.md` (B005 Closed)
  - `automated/pytest-expenses.log` (109 passed)
- **Jira Attachments:** `KAN-89-test-cases-build4.xlsx`, `KAN-89-test-report-build4.xlsx`.
