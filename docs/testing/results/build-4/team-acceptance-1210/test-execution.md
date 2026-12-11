# Test execution · 10 December 2026, Asia/Bangkok

## Source and environment

| Item | Verified value |
| --- | --- |
| KAN-93 baseline | `0eb2c2c10ba3fe9e53360d712829f75f82d2c949`, tree `8249b1d42c513fcaa1d2fb23337b7e5a340e6545` |
| PR #31 merge | `995790c275407fd0892715c2e0c9b4919e08d926` with KAN-93 and original member commit `094fdd2d8c1b022044cf73f68eaea950d2541107` as parents |
| Tested integration commit | `e2f06fb4a58db838ed577eb2de6861fbcc265a0c` |
| Runtime | Windows x64, Python 3.12.12, pytest 9.2.0, Flask 3.1.3, SQLAlchemy 2.1.9, psycopg 3.3.9, Node 24.11.1 |
| Pytest storage | Standard repository fixtures with disposable SQLite, dotenv disabled |
| PostgreSQL storage | Fresh PostgreSQL 17.12 loopback cluster, unique per-run and per-test databases, 14 application tables, Alembic `19a01e000005` |
| Email | Mocked delivery on isolated PostgreSQL, synthetic users, no external sends |

The original checkout contains the local Cypress files, report archives, `.gitignore` work and ignored `.env`. The baseline used a detached checkout within the isolated clone. The integration and the copied shared Cypress draft used separate worktrees. The test environments used explicit disposable database settings.

## Pytest

Collection used `python -m pytest -q --collect-only tests`. Execution used `python -m pytest -q tests` with JUnit enabled for the integrated suite. The re-collected baseline matched all 769 tracked KAN-93 IDs. The integrated collection contains 811 distinct IDs, including every baseline ID and 42 additional Recommendation nodes. No ID disappeared or changed. [Tracked KAN-93 IDs](../supabase-verification/automated/sqlite-test-ids.txt) · [42 added IDs](automated/added-test-ids.txt)

The detached KAN-93 rerun finished with **769 passed** and 382 warnings in 1,168.13 seconds. The integrated run finished with **811 passed** and 382 warnings in 1,908.79 seconds. JUnit records zero failures, errors and skips for the integrated run. [Baseline result](automated/baseline-pytest.txt) · [Integrated result](automated/integrated-pytest.txt)

The Recommendation coverage agents ran independently with coverage.py 7.18.0. All 56 unit nodes and all 185 Recommendation regression nodes passed. The 56 nodes are included in the 185, which are included in the integrated `tests/` suite.

| Measurement | Lines | Branches | Function entry |
| --- | --- | --- | --- |
| Unit | 236/591 (39.93%) | 65/214 (30.37%) | 14/49 |
| Recommendation regression | 563/591 (95.26%) | 199/214 (92.99%) | 49/49 |

An additional HTTP smoke reused the REC-S34 fixtures and passed the real Flask login with CSRF, analysis API, rendered Vietnamese page and financial-snapshot comparison. [Recommendation coverage](automated/recommendation-python-coverage.json) · [REC-S34 HTTP smoke](automated/recommendation-p1-smoke.txt)

## Disposable PostgreSQL

The reviewer extracted the 72 exact passing pytest node IDs from Nhan's log, copied the unchanged test files to an isolated test directory and supplied a PostgreSQL `app` fixture. The fixture verified the PostgreSQL dialect, database name and Alembic revision for each node. Each seed ran in a unique copy of the migrated template and was removed after the case. This fixture and its launcher are retained in the integration worktree's ignored `instance/kan95_pg_conftest.py` and `instance/run-kan95-postgres.py`. All 72 nodes passed. [Focused result and migration proof](automated/postgresql-17.12-focused.txt)

The separate `python tools/kan93/verify.py --run --local-port <port> --local-db <run-db> --output <directory>` run reached the same migration head from scratch and passed all 15 workflow and catalog scenarios. It verified a no-op migration replay, constraints, persistence across a fresh Flask process, mocked reminders, schedule rollback and independent PostgreSQL sessions. Its browser capture option was omitted. [Workflow log](automated/postgresql-17.12-workflows.log) · [Initial attempts](automated/postgresql-initial-attempts.txt)

| Flow | Verification |
| --- | --- |
| Account → Budget Period | PG-03 and PG-04 persisted registration and an owned funded period, and rejected duplicate and foreign access. |
| Budget confirmation → Expense Schedule | PG-05 and PG-06 verified exact funding and creation of 34 tasks with stable IDs on repeat. PG-15 injected a scheduling exception after the plan confirmation flushed and verified that the plan stayed generated with no tasks. |
| Expense transactions → Dashboard | PG-07 and PG-08 persisted planned and unexpected expenses and verified that editing and deletion changed the committed Dashboard total. |
| Expense history → Recommendations | PG-09 preserved finances when history was insufficient. Recommendation pytest exercises real Expense and Budget setup feeding analysis under sufficient history as well. |
| Payment status → Dashboard and email reminders | PG-10 and PG-11 verified due dates, suppression for paid or disabled reminders and mocked SMTP ledger behavior. |

The previously recorded KAN-93 run supplies live Supabase evidence. Integration retests used disposable loopback targets. [KAN-93 Supabase evidence](../supabase-verification/README.md)

## Browser setup

The Recommendation command is `python tools/recommendations/coverage.py system --output instance/recommendation-coverage` with locked Cypress 16.5.0 and its bundled Electron. The app fixture uses a disposable SQLite file and real browser requests. The shared local draft uses `npm run test:e2e`, Cypress 15.21.2 and a separate migrated SQLite server.

The integrated Recommendation suite passed **36 of 36** in Edge 158.0.4370.61 using Cypress 16.5.0. The pinned Electron attempt aborted on browser connection. Chrome stalled before its first fixture request. A temporary local launcher set `--browser edge`, while the pinned dependency, spec, fixture and coverage runner matched the integrated commit. The successful browser run measured 398/591 Python lines (67.34%), 170/214 branches (79.44%) and 47/49 AST-derived function entries in the system context. [Recommendation browser results and coverage](automated/recommendation-cypress-edge-results.json) · [Earlier attempts](automated/cypress-initial-attempts.txt)

The complete shared Chrome 158 run disabled video and passed 12 of 15 cases. Login, Budget Period, Budget Planning and Dashboard each passed all three cases. The three Expense cases reached the reloaded schedule and then failed exact-text assertions because the app rendered English for English sign-in. [Shared Cypress first complete run](automated/shared-cypress-results.json) · [Startup history](automated/cypress-initial-attempts.txt)

All three Expense cases passed on the targeted Chrome retest after changing only the three expected strings in a separate disposable copy. The existing checks verified SQLite task states and exact 75,000 and 120,000 VND records, plus rejection of a negative amount without a record. [Targeted retest result](automated/shared-cypress-locale-retest.json)

The integration worktree's ignored `instance/` holds the full pytest XML, coverage reports and the PostgreSQL run `postgres-5027be3370`. The separate shared Cypress worktree holds `run-C8mPlg` and the locale retest worktree holds `run-OhgMlI`.
