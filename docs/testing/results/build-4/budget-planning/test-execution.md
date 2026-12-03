# Budget Planning Test Report

| Run detail | Value |
| --- | --- |
| Component | Budget Planning |
| Testing scope | All 60 registered cases, BP-01 through BP-60 |
| Build version | KAN-83 Build 4 package |
| Tested commit SHA | `main` base `499e66083820f3859abdf46c386fd6442ad84a83` plus uncommitted changes from PR #19 (`dd6779c`) and the UC12 fixes |
| Local source fingerprint | SHA-256 `daabaffb7b8b0f86b32215d9f6bc42dd050e830d395e221b63a3d16099e89f5b` |
| Tester | Budget Planning verification |
| Execution date and timezone | Browser 1 December 2026. Automated rerun 3 December 2026. Asia/Ho_Chi_Minh. |
| Operating system | Debian GNU/Linux 13 |
| Browser and version | Headless Chromium 158.0.8127.0, 1440 × 980, Vietnamese and English |
| Database and environment | Isolated SQLite fixtures and a separately migrated SQLite file for Chromium. Python 3.12.14, Flask 3.1.3 and pytest 9.2.0. |
| Tested Use Case IDs | UC05, UC06, UC08–UC12 and UC27–UC29, including cross-owner cases |

## Automated execution commands

```sh
python -m pytest -q --tb=short --disable-warnings --junitxml=instance/pytest-full-regression.xml tests
```

The 3 December focused run recorded **66 passed**. The full regression rerun recorded **657 passed**. Both had zero failures, errors, and skips. These counts describe pytest nodes. The case register counts 60 unique Budget Planning cases.

The 1 December Chromium run covered BP-04, BP-05, BP-14, BP-28, BP-49, BP-56, BP-57, BP-59 and BP-60. An HTTP test submitted the check-in form for a valid task twice. Both requests redirected and the database contained one purchase of 12,785 VND. An unknown task returned HTTP 404.

## Result counts

| Outcome | Count |
| --- | ---: |
| Total test cases | 60 |
| PASS | 60 |
| FAIL | 0 |
| BLOCKED | 0 |
| SKIPPED | 0 |
| NOT RUN | 0 |

## Identified defects

- **BP-D02 / BP-39.** Local retest PASS under the approved UC10-includes-UC11 flow. Confirm created 34 tasks and zero actual expenses. Repeating confirmation preserved all 34 IDs. The historical FAIL remains in the Build 3 results.
- **UC12 regression on PR #19 / BP-28 and BP-40–43.** Local retest PASS after restoring the original schedule route. Day, Week and Month opened in Chromium. With D2, the original Food limit stayed at 90,000 VND while Expense Planning displayed the adjusted 100,000 VND.
- **BP-D03 / BP-59.** Local retest PASS. Both schedules displayed “Tiền trọ” in Vietnamese, “Rent” in English and “Cinema” in both. The historical FAIL remains in the Build 3 results.
- **UC28–29 / BP-44–58.** All 15 cases passed on the local candidate. Their earlier NOT RUN rows remain in the Build 3 results.

## Testing limitations

The run used SQLite with synthetic accounts and financial data. The browser run covered the listed Chromium checks. The other Budget Planning cases used Flask requests or service-level fixtures. Results identify this local source snapshot. Live PostgreSQL and deployment were outside this run.

## Evidence links

- [Results by test case](test-results.csv)
- [Defect retests](defects.md)
- [3 December focused pytest log](automated/pytest-budget-planning-2026-12-03.log) and [JUnit XML](automated/pytest-budget-planning-2026-12-03.xml)
- [3 December full regression log](automated/pytest-full-regression-2026-12-03.log) and [JUnit XML](automated/pytest-full-regression-2026-12-03.xml)
- [1 December full regression log](automated/pytest-full-regression.log) and [JUnit XML](automated/pytest-full-regression.xml)
- [Chromium session](automated/browser-session.log) and [screenshot index](evidence/README.md)
- [HTTP schedule and check-in results](automated/schedule-check.log)
- [Run metadata](automated/run-metadata.json)
- [Build 3 historical results](../../build-3/budget-planning/test-results.csv)
