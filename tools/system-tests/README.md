# PA5 system tests

The shared Cypress runner exercises Budget Companion on a disposable local Flask
instance. The core suite migrates a fresh SQLite database and creates synthetic
accounts. The Recommendation suite reuses the reviewed UC23–UC26 Cypress tests
and their existing scenario fixture in a separate disposable SQLite database.
Cypress runs browser interactions and HTTP checks against the real app with CSRF
enabled. Test-only fixture routes bind to loopback, use a per-run token and are
absent from the production factory. The runner removes both databases, the
synthetic credentials and the instrumented assets when it exits.

## Install and run

Use Python 3.12, Node.js 22 LTS and Chrome. From the repository root on macOS or
Linux:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-verified.txt -r tools/recommendations/requirements.txt
cd tools/system-tests
npm ci
BUDGET_PYTHON=../../.venv/bin/python npm run test:e2e
```

From the repository root in Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-verified.txt -r tools/recommendations/requirements.txt
Set-Location tools/system-tests
npm ci
$env:BUDGET_PYTHON = '..\..\.venv\Scripts\python.exe'
npm run test:e2e
```

Use `npm run verify` to check the pinned Cypress installation. To choose another
Cypress-supported browser, set `BUDGET_BROWSER` to its name or executable path.
To change the parent directory for the evidence, set `BUDGET_E2E_OUTPUT`.

For a focused check set `BUDGET_E2E_SUITE` to `core` or `recommendations`. Within
one suite, `BUDGET_E2E_SPEC` can select a spec, such as
`cypress/e2e/core-dashboard.cy.js`. Run both suites to regenerate the project
coverage and traceability exports. A failed test or runner error exits with a
nonzero code.

## Evidence

Each invocation prints its unique `instance/cypress-runs/run-*` directory.

| Output | What it contains |
| --- | --- |
| `environment.json` | Tested commit, checkout status, browser and runtime versions |
| `core/` and `recommendations/` | Per-case Cypress JSON, JUnit XML, screenshots and local Flask logs |
| `python-coverage.json`, `python-coverage.xml` | Coverage.py results for all Python under `app/`, limited to app startup and system requests |
| `python-requests-only.json`, `python-summary.json` | Request-only cross-check, plus executable-statement, method-entry and branch totals |
| `javascript-coverage.json`, `javascript-summary.json` | Istanbul statement, function and branch counts for all first-party scripts in `app/static/js/` |
| `scenario-results.csv`, `use-case-coverage.csv` | Observed outcomes joined to UC01–UC31, including the count of unique passing cases for each use case |
| `feature-results.csv`, `functional-coverage.json` | Feature-to-case mapping and coverage totals for Build 4 and the full Vision inventory |

### How to read the three measurements

- **Python.** Coverage.py counts executable statement lines and branch arcs.
  The method count uses the first executable line of each Python function or
  method. The report separates the request-only context from the app-startup
  plus request total. Fixture data creation, fixture endpoints and pytest
  execution do not contribute to the system counts.
- **Browser JavaScript.** Istanbul instruments the app's JavaScript in the
  disposable server. Cypress records counters from loaded pages. Scripts with
  no counter hits remain in the denominator. HTTP-only Cypress cases contribute
  to Flask coverage. Browser interactions exercise the JavaScript.
- **Functional.** A feature is covered when each listed evidence case passed.
  The Build 4 denominator keeps documented SHOULD items and excludes the seven
  Vision LATER features (F21–F27). The report also includes the full 38-feature
  inventory. A mapped case verifies the documented behavior in its row. Review
  the limits column for partial implementations or evidence.

Coverage runs and pytest runs produce distinct results. [Cypress HTTP requests](https://docs.cypress.io/api/commands/request) · [Coverage.py measurement contexts](https://coverage.readthedocs.io/en/latest/contexts.html)

Scenario IDs E2E-01–18 preserve the original KAN-100 suite. The PA5 scenarios
trace to the [use-case index](../../docs/requirements/use-case-index.md) and
[Vision feature list](../../docs/requirements/functional-requirements.md).
REC-S01–36 come from the existing Recommendation suite. Live PostgreSQL and
scheduled SMTP verification use separate project procedures.
