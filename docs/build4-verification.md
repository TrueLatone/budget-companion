# Build 4 verification

## KAN-94 deployment candidate

The [KAN-94 verification package](testing/results/build-4/deployment-verification/README.md) records the merged baseline, all 18 local production-mode smoke cases, PostgreSQL 17.12 migration and TLS, the 848-pass full SQLite regression, and the staged deployment instructions. Actual cloud deployment and external delivery have separate pending evidence.

## KAN-92 integration acceptance

KAN-92 uses the integrated Build 4 baseline at `6b283d2`. The team confirmed
the Payment Reminder, Notification Preference and Dashboard rules and approved
scheduled email as a UCS v1.2 extension. The
[integration acceptance package](testing/results/build-4/integration-acceptance/README.md)
contains case results, migration checks, browser and SMTP evidence, defect
retests and the KAN-94 handoff. The final regression passed 769 tests and
preserved all 738 baseline test IDs. Earlier Budget Planning and Account
evidence records their original runs. KAN-93 tracks Supabase test integration.
KAN-94 tracks release deployment, scheduled delivery and external inbox checks.

## KAN-93 database verification

The scoped [KAN-93 report](testing/results/build-4/supabase-verification/README.md)
records 769 passing SQLite regression tests and PG-01 through PG-15 passing on
both disposable PostgreSQL and the authorized Supabase test project. After
removing creator-specific default grants for two API roles, the Session pooler
run reached `19a01e000005` on PostgreSQL 17.12 and verified 14 application
tables. Deployment and external email delivery remain KAN-94 work.

## Budget Planning verification

The KAN-83 package uses `main` at `499e66083820f3859abdf46c386fd6442ad84a83` as its base, with selected PR #19 changes from `dd6779c` and local fixes for the original schedule. KAN-88 verified the packaged source on 1 December 2026 with synthetic accounts and data.

| Check | Result | Evidence |
| --- | --- | --- |
| Budget Planning cases | 60 passed, zero failed, blocked, skipped, or not run | [Case results](testing/results/build-4/budget-planning/test-results.csv) |
| Focused pytest rerun | 66 passed, zero failures, errors, or skips on 3 December | [Console log](testing/results/build-4/budget-planning/automated/pytest-budget-planning-2026-12-03.log) |
| Full pytest regression | 657 passed, zero failures, errors, or skips | [Console log](testing/results/build-4/budget-planning/automated/pytest-full-regression.log) |
| Chromium 158 | Nine Budget Planning cases exercised via visible user controls | [Browser session](testing/results/build-4/budget-planning/automated/browser-session.log) |
| Local startup | SQLite migration reached `19a01e000004`. Home and Login returned HTTP 200. | [Startup log](testing/results/build-4/budget-planning/automated/zip-startup.log) |
| Schedule and check-in | UC12 used original limits. A valid check-in and its retry produced one actual expense. | [HTTP checks](testing/results/build-4/budget-planning/automated/schedule-check.log) |

Build 3 historical results are available in the [Build 3 workspace](testing/results/build-3/budget-planning/). See the [Build 4 execution report](testing/results/build-4/budget-planning/test-execution.md) for the environment, source fingerprint, and limitations. Live PostgreSQL and deployment were outside this run.
