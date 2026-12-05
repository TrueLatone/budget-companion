# Build 4 Account and Cross-Module System Test Report

| Run detail | Value |
| --- | --- |
| Scope | KAN-87 · UC01–UC07 and UC31, plus scoped cross-module workflows |
| Initial tested candidate | `59edced067564e240714701f9c41c5541c697dd8` |
| Candidate tree | `13b6cfdb391ffd4aef95323e9dc1586d523c9418` |
| Defect retest source | `7443a938546c89f515503d630240df4d224e8e9b` |
| Retest tree | `6e739d65f91cc6d127fbb03ddf40bc0d9aa91ba6` |
| Execution date and timezone | 5 December 2026 · Asia/Bangkok · UTC+07 |
| Environment | Windows, Python 3.12.16, pinned dependencies, Chrome 158.0.8127.38 and disposable SQLite |
| Migration head | `19a01e000004` |
| Tester | KAN-87 local verification |

The candidate checkout was clean before testing. Its prior regression and
backup manifest matched the exact commit and tree. Existing Build 3, Build 4
and UC04, UC07 and UC31 records remain the prior execution history. The
submitted Vision, use-case specification and workbook supplied the expected
outcomes. This work records new executions and appends the two defect retests.

## Primary cases

| Use case | Designed | PASS | FAIL | BLOCKED | NOT RUN |
| --- | ---: | ---: | ---: | ---: | ---: |
| UC01 Registration | 5 | 5 | 0 | 0 | 0 |
| UC02 Login | 5 | 5 | 0 | 0 | 0 |
| UC03 Logout | 5 | 5 | 0 | 0 | 0 |
| UC04 Profile Management | 5 | 5 | 0 | 0 | 0 |
| UC05 Create a Monthly Budget Period | 5 | 5 | 0 | 0 | 0 |
| UC06 View or Switch a Budget Period | 6 | 6 | 0 | 0 | 0 |
| UC07 Notification Preferences | 5 | 5 | 0 | 0 | 0 |
| UC31 Payment Reminders | 5 | 5 | 0 | 0 | 0 |
| **Primary total** | **41** | **41** | **0** | **0** | **0** |

The 25 supporting cases include overlapping budget-period designs, mobile
and locale checks, and the cross-module scenarios. The case register marks
these separately so they do not inflate primary design counts. The latest
result for each unique case is **66 PASS, 0 FAIL, 0 BLOCKED and 0 NOT RUN**.
The candidate had two genuine supporting failures. Both remain in the CSV
at the original SHA and have named PASS retests at the fix SHA.

## Targeted History dialog retest

KAN87-X13 passed on `29a9df589870f47ea9fea404e8e7f47028861ee8`
(tree `cb8b5c608eca2a99b14994ee701dcb52a7da206b`). Chrome used verified
local copies of the app's pinned Bootstrap 5.3.3 CSS and JavaScript.
The native Edit / Delete dialog opened for the selected transaction in
EN and VI. Cancel, Escape and Close dismissed it without a write. Save
updated only the selected amount. Cancelled deletion kept both synthetic
rows, and confirmed deletion removed just the selected row.

The original BLOCKED result remains in the register. This targeted
retest changed no application source and reused the existing full
regression result. [Screenshots and execution evidence](evidence/kan87-x13-retest/README.md)

## Automated execution

| Execution | Source | Pytest nodes |
| --- | --- | --- |
| Prior full regression | Exact candidate | 738 passed, 376 warnings |
| Prior focused regression | Exact candidate | 231 passed, 26 warnings |
| New targeted system run | Exact candidate | 69 passed, 78 warnings |
| New affected regression | Defect fix | 143 passed, 2 warnings |
| Full regression | Defect fix | 738 passed, 376 warnings |

The previous full regression was reused for the unchanged initial candidate.
The separate full run followed the two application fixes. Collection on the
fix retained all 738 candidate pytest IDs, including the 727 prior IDs and the
11 UC31 additions. The model and migration files match the initial candidate.
The Chrome fixtures migrated a fresh SQLite file for each run.

Run the following commands from the applicable tested source revision in the
pinned environment. Point `$kan87Package` to the permanent evidence folder
when testing an earlier checkout. The case log identifies which source each
browser suite used.

```powershell
$kan87Package = 'C:/path/to/KAN-87-2026-12-05'
$kan87Output = Join-Path $env:TEMP 'kan87-reproduction'
$kan87Nodes = Get-Content "$kan87Package/automated/pytest-selection.txt"
python -m pytest -v --tb=short -p no:cacheprovider --junitxml="$kan87Output/system.xml" @kan87Nodes
python -m pytest -q --tb=short -p no:cacheprovider --junitxml="$kan87Output/fix-full.xml"
python "$kan87Package/reproduction/kan87_browser.py" "$kan87Output/account" --suite account
python "$kan87Package/reproduction/kan87_browser.py" "$kan87Output/periods" --suite periods
python "$kan87Package/reproduction/kan87_browser.py" "$kan87Output/cross" --suite cross
python "$kan87Package/reproduction/kan87_browser.py" "$kan87Output/modal" --suite modal
```

## Conclusions and evidence

UC31 passed under the current implementation policy. The four provisional
policy decisions and Dashboard acceptance remain open. History filtering,
native dialog interaction, edit and delete submissions, totals, and the rest
of the scoped design checks were exercised locally.

- [Test case inventory](test-cases.csv) and [case-level execution rows](test-results.csv)
- [Cross-module summary](cross-module-summary.md) and [defect records](defects.md)
- [Requirements acceptance limitations](acceptance-limitations.md)
- [Candidate browser log](evidence/browser-candidate.json) and [browser retests and blocker](evidence/browser-retests.json)
- [Targeted pytest log](automated/pytest-kan87.log) and [JUnit](automated/pytest-kan87.xml)
- [Fix-focused pytest log](automated/pytest-fix-focused.log) and [JUnit](automated/pytest-fix-focused.xml)
- [Fix full regression log](automated/pytest-fix-full.log) and [JUnit](automated/pytest-fix-full.xml)
- [Execution metadata](automated/run-metadata.json) and [prior archive verification](automated/baseline-evidence.json)
- [Test ID preservation](automated/collection-verification.txt)
- [Screenshot index and procedure notes](evidence/README.md)
