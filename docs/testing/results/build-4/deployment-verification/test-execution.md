# Test execution · 11 December 2026

| Scope | Command and environment | Observed outcomes |
| --- | --- | --- |
| Ordinary regression | CPython 3.12.12, disposable SQLite and the exact ordinary pytest command | 848 passed, 0 failed, 0 errors, 7 PostgreSQL-only skips |
| Test ID retention | Collected from the previous verified 841-node source and this 855-node source | 841 retained, 14 new production nodes, 0 missing or renamed |
| PostgreSQL regression | TLS-enabled disposable 17.12, six local workers, guarded isolated schemas, separate migration database | 578 passed, 0 failed, 0 errors, 0 skipped |
| Local production smoke | WSGI entry point with Waitress, loopback HTTPS, distinct PostgreSQL runtime role; actual HTTP and Edge for both viewports | 18 passed, 0 failed, 0 blocked, 0 not run |
| Actual staging smoke | Approved infrastructure and base URL pending | 0 passed, 2 blocked at infrastructure preflight, 16 not run |

[Regression and ID comparison](automated/regression.json) · [14 new IDs](automated/added-test-ids.txt) · [Smoke outcome matrix](smoke-test-results.csv)

The verified core runtime was Flask 3.1.3, SQLAlchemy 2.1.9, psycopg 3.3.9 and pytest 9.2.0. The exact ordinary command `python -m pytest -q tests` passed in 327.63 seconds. The parallel SQLite replay independently recorded the same outcomes in JUnit. The PostgreSQL selection covered Accounts, Budgets, Expense and concurrency, Dashboard, Recommendations, reminder eligibility and email, constraints and migrations. The configured fixture used migrated mode, while designated metadata, offline SQL and SQLite-specific cases preserved their own execution method. The verified guard code and migration files match main.

The local HTTPS smoke tested revision `9262259d7717eade4a538e608b40e8c0c2044650`; the WSGI implementation is commit `4b93b07c6322cec4d574b0d2454575c4c8e55aba`. The exact final SQLite test source revision is recorded in the regression JSON. The local HTTPS HTTP client verified the disposable CA and hostname. Playwright used that same verified loopback origin and allowed its test certificate within the local browser context. No certificate override is applied for hosted origins.

Production dependencies were installed in a clean Python environment using requirements-production.txt, and wsgi:app connected successfully with no pytest installed. Dependency resolution was also verified for Linux x86-64. Existing Cypress test behavior and the earlier separate shared-draft and localization outcomes remain recorded in [PR #34](../team-acceptance-1210/kan97-review.md#browser-retest-and-repository-hygiene).

## Existing browser coverage

The unchanged locked Recommendation Cypress spec passed **36 of 36** on this candidate in Edge 158. The earlier launch stalled at the first fixture request. A trace showed the local single-threaded HTTP fixture waiting on an idle socket. A disposable launcher bounded idle request read time while retaining the candidate fixture, existing spec and lockfile. The plain shared Cypress draft retains its prior **12/15 as written** result and the three passes from the separate locale-adjusted retest. [Cypress result](automated/recommendation-cypress.json) ? [Prior shared draft and locale retest](../team-acceptance-1210/test-execution.md#browser-setup)
