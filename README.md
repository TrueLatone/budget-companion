# Budget Companion - PA5 Group 10

A Flask application for individual student budgeting in integer VND. It provides
accounts, monthly budget periods, Saving/Balanced/Lifestyle plans, custom expenses,
daily/weekly/monthly schedules, Smart Check-in, History, Dashboard, opt-in reminder
preferences, spending patterns (F14), qualified-history forecasts (F15),
feedback-based follow-up timing (F20) and budget alerts (F32). Recommendations do
not automatically rewrite confirmed financial records.

## Requirements and installation

Accepted execution environment: Python **3.12.12**, Node **24.11.1**, Cypress
**15.21.2** and Chrome **159** on Windows. Git is needed by the testing agents for
provenance. Node versions supported by the pinned Cypress manifest are listed in
`tools/system-tests/package.json`. The application uses Flask, SQLAlchemy,
Flask-Migrate/Alembic and Jinja; tests use pytest, coverage.py and Istanbul.

Run these PowerShell commands from this `Source/` directory (or a Git clone root):

```powershell
py -3.12 -m venv .venv
$py = (Resolve-Path '.venv/Scripts/python.exe').Path
& $py -m pip install -r requirements-verified.txt -r tools/recommendations/requirements.txt
npm.cmd ci --prefix tools/system-tests
```

The two Python manifests pin runtime and test dependencies; the system-test
`package-lock.json` pins Node dependencies. No global Cypress installation is
needed. Installation downloads dependencies; normal page styling uses Bootstrap
CDN assets. No Supabase account or paid service is needed for local execution.

On Linux/macOS use `python3.12 -m venv .venv`, `.venv/bin/python` and `npm` in place
of the Windows executable names below, with equivalent shell environment exports.

## Local SQLite application

Use this configuration explicitly so inherited hosting settings cannot select a
remote database. Environment variables take precedence over the factory's default
dotenv loading; the two disable flags also prevent loading unrelated dotenv files.
`.env.example` is a safe example, not an account or production configuration.

```powershell
$py = (Resolve-Path '.venv/Scripts/python.exe').Path
$env:PYTHON_DOTENV_DISABLED = '1'
$env:FLASK_SKIP_DOTENV = '1'
$env:FLASK_DEBUG = '0'
$env:SESSION_COOKIE_SECURE = 'false'
$env:FLASK_SECRET_KEY = & $py -c "import secrets; print(secrets.token_hex(32))"
$env:DATABASE_URL = 'sqlite:///budget_companion_dev.db'
& $py -m flask --app app db upgrade
& $py -m flask --app app run --host 127.0.0.1 --port 5000
```

Alembic upgrades the local SQLite schema; Flask-SQLAlchemy resolves this relative
database under `instance/`. Visit `http://127.0.0.1:5000/register`, register a new
synthetic account, then log in. Keep the generated secret stable for that session.
Choose another unused port if 5000 is occupied. No demonstration account or real
user data is distributed. Schema initialization is explicit; no remote migrations
or scheduler activation are needed.

## Testing and separate coverage reproduction

The application database above, the disposable automated-test databases and any
hosted PostgreSQL database are separate configurations. Clear inherited database
test overrides before collection or execution:

```powershell
Remove-Item Env:TEST_DATABASE_URL,Env:TEST_MIGRATION_DATABASE_URL,Env:TEST_SCHEMA_MODE -ErrorAction SilentlyContinue
```

For a fresh source ZIP extraction, initialize **local provenance only** before
running the existing agents, which call Git. The distributed archive has no `.git`.
Skip this block in an existing clone whose repository root is this source folder.

```powershell
git init -b local-pa5-reproduction
git add .
git -c user.name='Local PA5 reproduction' -c user.email='reproduction@example.invalid' commit -m 'Local extracted PA5 source snapshot'
```

That creates a new local reproduction SHA, not the historical tested SHA. The
accepted revision and supplied raw evidence keep their original identities. Do not
publish the local reproduction repository or add private runtime files.

Run all isolated unit tests with one command; it also exports separate unit
coverage, JUnit results, component coverage and AST function-entry counts:

```powershell
& $py -m tools.unit --output instance/unit-NEW
```

The unit agent selects the isolated recommendation subset and rejects integration
fixtures/database connections. Its scope is all Python under `app/`, including
unexecuted files. Always choose a new output directory. `coverage.json`,
`coverage.xml`, `entries.json`, `components.csv`, `summary.json`, `sources.json`
and `results.xml` describe that new execution.

Run the complete Cypress system tests and their separate Python/JavaScript
coverage with the existing instrumented runner:

```powershell
$env:BUDGET_PYTHON = $py
$env:BUDGET_E2E_OUTPUT = Join-Path (Get-Location) 'instance/system-NEW'
Remove-Item Env:BUDGET_E2E_SUITE,Env:BUDGET_E2E_SPEC -ErrorAction SilentlyContinue
npm.cmd run test:e2e --prefix tools/system-tests
```

The runner creates a unique `run-*` output, starts loopback-only fixtures on
disposable SQLite, runs both `core` and `recommendations`, then removes temporary
databases, credentials and instrumented assets. It exports Python JSON/XML and
method details, request-only Python JSON, Istanbul JSON/summary, Cypress case
results/JUnit, scenario/UC/feature mappings and execution metadata. Do not substitute
a filtered suite or combined pytest integration coverage for these measurements.
`npm.cmd run verify --prefix tools/system-tests` checks the installed Cypress binary.

Python system coverage includes **application startup plus actual system HTTP
requests** and excludes fixture seeding, fixture routes and pytest. Request-only
coverage is a separate diagnostic. Python function coverage uses the first
executable body line of every AST function/method, not a call profiler. Branch
coverage is measured and reported; PA5 specifies an 80% statement gate, not an
80% function or branch gate. Agent/component details are in `tools/unit.py`,
`tools/recommendations/testing-agents.md` and `tools/system-tests/README.md`.

## Accepted results and source identity

Tested source: **`378927b605bb8c7b575890a374f57caa1e8836cb`**. Its application,
migrations, dependencies, tests and instrumentation are unchanged by this
documentation cleanup. Original PR #41 contributor ancestry and the PERF01
batch-loading correction are retained. The additive submission's `Coverage/`
folder contains original exports and provenance; its index records the final
publication SHA, checksums, original commands and measurement scopes.

| Layer | Passed tests | Statement | Function/method entry | Branch |
| --- | --- | --- | --- | --- |
| Isolated Python unit | 327 | 3450/4177 = 82.60% | 302/376 = 80.32% | 803/1218 = 65.93% |
| Python system: startup + HTTP | 247 Cypress scenarios | 3565/4177 = 85.35% | 328/376 = 87.23% | 872/1218 = 71.59% |
| Browser JavaScript system | Same 247 scenarios | 457/517 = 88.39% | 73/78 = 93.58% | 250/346 = 72.25% |

JavaScript percentages retain Istanbul's native reported precision. Request-only
Python is 2276/4177 = 54.49%, reported separately. All 31 implemented UCs have at
least five passing automated scenarios. Feature coverage is **31/38 = 81.58%** of
the original Vision; 31/31 Build 4 coverage is supplementary. F21-F27 Shared Living
Expense Management are deferred and remain in the 38-feature denominator. See
`tools/system-tests/feature-traceability.csv`, `docs/requirements/use-case-index.md`
and `docs/requirements/functional-requirements.md` for mapping and scope.

These are accepted earlier executions, not new runs of this documentation change.
Additional accepted checks: 80 integrity passes with seven PostgreSQL-specific
skips; ten batching regression passes. PERF01 Dashboard requests at 1,000 initial
expense records per account and ten concurrent users improved from 20/20 timeouts
at 30 seconds to zero timeouts, median 6.446s and p95 7.333s. These bounded SQLite
results support a supervised local demonstration, not production certification.

## Optional PostgreSQL/Supabase and deployment

Local SQLite is the default lecturer setup. Hosted operation is separate: use
private environment variables with the current provider's connection parameters,
verified TLS/CA and trusted-host settings, following `app/production.py` and
`tools/deployment/`. Never put credentials into this source or reuse live hosting
credentials for tests. `requirements-production.txt`, `render.yaml`,
`gunicorn.conf.py` and `wsgi.py` describe the existing Linux deployment entry point
`gunicorn -c gunicorn.conf.py wsgi:app`. Hosting schema changes require a separate
authorized procedure. The Blueprint declares manual deployment; this README does
not request deployment, database migration or email scheduling on a hosted service.

## Limitations

Large histories retain latency; PostgreSQL-specific concurrency/integrity checks
were not executed in the accepted SQLite run. Forecasting keeps the existing
30-day history eligibility rule, including short-month limitations. Feedback uses
stored prior plan ratings without timestamps. Scheduled SMTP, final hosting,
physical-phone behavior and additional browser engines remain unverified; known
documented defects remain. F21-F27 shared living features are future work.
