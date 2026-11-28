# Test execution report

| Run detail | Value |
| --- | --- |
| Component | expense-and-checkin |
| Testing scope | Functional, UI, and Regression Testing for Expense Planning & Smart Check-in (UC11–UC21, Integration) |
| Build version | Build 3 |
| Tested commit SHA | 440b3f7 |
| Tester | Expense verification |
| Execution date and timezone | 2026-11-28 (UTC+7) |
| Operating system | Windows 11 Pro 64-bit |
| Browser and version | Contributor-reported Chrome 131 and Edge 131 |
| Database and environment | Submitted automated log used the SQLite test fixtures. Local PostgreSQL 16 is reported without execution evidence. |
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
- B002's active-view control was corrected in the PR #17 integration merge `e5b09c6` and reached main through PR #20. B003 and B004 also reached main through that integration.

## Testing limitations

- Direct UI view navigation is limited to Day view by default; Month and Year views require manual query parameter manipulation (`?view=month`, `?view=year`) due to defect B005.
- Advanced keyword search and multi-criteria History filtering are proposals beyond the current Build 3 scope. Vision v1.2 has no F39 assignment.
- Newest-first sorting is verified. Date ranges can still span multiple owned months under UC19.
- The submitted console log supports the SQLite automated run. Browser and PostgreSQL claims need run-specific evidence to count as acceptance.

## Evidence links

- [Automated pytest execution log](automated/pytest-expenses.log)
- [Defect report B005](defects.md)
- [Test results CSV](test-results.csv)
