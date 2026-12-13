# Shared Cypress system tests for PA5

This suite covers the budget workflow in the browser, using the application's login,
month, plan, and expense forms with CSRF enabled. Each invocation migrates a fresh
SQLite database, binds Flask to a random loopback port, and creates synthetic
accounts. Cases that change data use separate accounts. The launcher removes the
database and fixture credentials after the run.

## Install

From the repository root, create a Python 3.12 environment and install dependencies.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-verified.txt
cd tools/system-tests
npm ci
```

Use Node.js 22 LTS and an installed Chrome browser. The lockfile pins Cypress
15.21.2. Run `npm run verify` to check the Cypress installation.

## Run

From `tools/system-tests` on macOS or Linux:

```sh
BUDGET_PYTHON=../../.venv/bin/python npm run test:e2e
```

From the same directory in PowerShell, after creating the Python environment with
`py -3.12 -m venv .venv` from the repository root:

```powershell
$env:BUDGET_PYTHON = '..\..\.venv\Scripts\python.exe'
npm run test:e2e
```

Use `BUDGET_BROWSER` to select another Cypress-supported browser or pass its
executable path. Set `BUDGET_E2E_OUTPUT` to choose the parent directory for the
reports. A failed assertion or startup error exits with a non-zero code.

## Export results

Each run writes to a new `instance/cypress-runs/run-*` directory by default.
The terminal prints the directory. Attach the files below to a review or import
the XML into a JUnit report viewer.

| Output | What it contains |
| --- | --- |
| `cypress-results.json` | Browser and Cypress versions, totals and the result for each scenario ID |
| `results-*.xml` | JUnit results with assertion failures |
| `environment.json` | Git commit, whether the checkout was clean, runtime, timestamps and exit code |
| `screenshots/` | Failure captures and EN desktop and VI mobile captures from the Dashboard scenarios |
| `flask.log` | Startup and web request logs for local troubleshooting |

A startup failure may only produce `environment.json` and `flask.log`.
Review the JSON and screenshots before sharing. Keep generated files in the
run directory rather than committing them.

## Scenario coverage

| IDs | Workflow |
| --- | --- |
| E2E-01–03 | Login with valid, incorrect and empty credentials |
| E2E-04–06 | Create a funded month, reject a duplicate, and persist explicitly zero funds |
| E2E-07–09 | Generate three D1 plans, verify fund and priority rules, and reject insufficient P0 funds |
| E2E-10–12 | Check in under and over budget and reject a negative amount |
| E2E-13–15 | Distinguish drafts from confirmed funds, reconcile a persisted expense, and switch owned months |
| E2E-16–18 | Confirm a plan and open its schedule, verify provisional spending and unallocated funds, and check language and mobile navigation |

E2E-01–15 retain the IDs from the
[Build 4 shared Cypress results](../../docs/testing/results/build-4/team-acceptance-1210/automated/shared-cypress-results.json).
E2E-16–18 cover shared flows checked for KAN-99. Shared browser commands and
selectors live in `cypress/support/`. The
[Recommendation coverage runner](../recommendations/testing-agents.md) continues
to collect that module's tests and code coverage separately.
