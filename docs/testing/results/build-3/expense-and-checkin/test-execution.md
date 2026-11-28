# Test execution report

| Run detail | Value |
| --- | --- |
| Component | expense-and-checkin |
| Testing scope | Functional, UI, and Regression Testing for Expense Planning & Smart Check-in (UC11–UC21, Integration) |
| Build version | Build 3 |
| Tested commit SHA | 440b3f7 |
| Tester | Phan Nguyễn Tuấn Anh |
| Execution date and timezone | 2026-11-28 (UTC+7) |
| Operating system | Windows 11 Pro 64-bit |
| Browser and version | Google Chrome 131.0 / Microsoft Edge 131.0 |
| Database and environment | SQLite in-memory (Automated tests) / PostgreSQL 16 (Local) |
| Tested Use Case IDs | UC11, UC12, UC13, UC14, UC15, UC16, UC17, UC18, UC19, UC20, UC21, INT |

## Automated execution commands

```bash
# Full test suite execution for Expense module
.venv\Scripts\python.exe -m pytest tests/test_expenses.py tests/test_expense_presentation.py -v

# Verification of duplicate submission and retry tokens
.venv\Scripts\python.exe -m pytest tests/test_expenses.py -k "duplicate or token" -v
```

## Result counts

| Outcome | Count | Percentage |
| --- | ---: | ---: |
| Total test cases | 62 | 100.0% |
| PASS | 61 | 98.4% |
| FAIL | 1 | 1.6% |
| BLOCKED | 0 | 0.0% |
| SKIPPED | 0 | 0.0% |
| NOT RUN | 0 | 0.0% |

## Identified defects

- **Defect B005 (Medium - Open):** Missing Day / Month / Year view switcher controls on Expense Planning header (`app/templates/pages/expenses.html`). Affects test case `TC-UC13-UI02`.
- *(Historical Build 3 Defects Closed: B001, B002, B003, B004 — verified resolved in commit `440b3f7`)*

## Testing limitations

- Direct UI view navigation is limited to Day view by default; Month and Year views require manual query parameter manipulation (`?view=month`, `?view=year`) due to defect B005.
- Advanced keyword search and multi-criteria filtering for Expense History are out-of-scope for Build 3 (proposed for Build 4 under F39).

## Evidence links

- [Automated pytest execution log](automated/pytest-expenses.log)
- [Defect report B005](defects.md)
- [Test results CSV](test-results.csv)
