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
