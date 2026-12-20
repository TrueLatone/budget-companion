# Budget Companion — Group 10

**Project:** Responsive web application for student renters to plan and monitor living expenses.  
**Status (9 December 2026)** KAN-92 is merged into the Build 4 baseline.
The full local regression passed **769 tests**, preserving all 738 baseline test
IDs. KAN-93 verified the migration and all 15 acceptance cases on a separate
Supabase test database. KAN-94 covers release deployment, scheduled delivery and external
mail verification. See [Build 4 verification](docs/build4-verification.md).

| Build | Verified source/history | Status |
|---|---|---|
| Build 1 | `3d742a9`, merged through PR #7 on 3 November | Earlier integrated baseline; [original evidence](docs/build1-verification.md) |
| Build 2 Core Alpha | Main `871aee6`, 7 November; planned milestone 15 November | [Retrospective](docs/build2-retrospective.md), no published Release |
| Build 3 Beta candidate | `440b3f7` baseline plus Dashboard and testing integrations, 28 November | [Verification and limitations](docs/build3-verification.md) |
| Build 4 Budget Planning package | `499e660` base with KAN-83 changes verified by KAN-88, 1 December | [Build 4 verification](docs/build4-verification.md) |
| Build 4 integration acceptance | `6b283d2` baseline with the KAN-92 email payment reminder extension | [KAN-92 verification](docs/testing/results/build-4/integration-acceptance/README.md) |

KAN-21/23/25/27 plus KAN-71/63 and KAN-59 share authenticated ownership and
the canonical database. See the [changelog](CHANGELOG.md) and
[PA4 component testing scope](docs/pa4-test-coverage-matrix.md).

## Technical stack

- Backend: Python 3.11+, Flask, Flask Blueprints / Application Factory; current verification uses Python 3.13.14.
- Frontend: Jinja2 + Bootstrap 5 + vanilla JavaScript.
- ORM: Flask-SQLAlchemy; migrations: Flask-Migrate.
- Database: PostgreSQL managed by Supabase (`DATABASE_URL`).
- Verification: SQLite regression and disposable PostgreSQL. KAN-93 also verified the separate Supabase test database. KAN-94 tracks deployment verification.
- Testing: pytest. No GitHub Actions workflow is configured in this repository yet.

## Getting started

### 1. Prerequisites

Install Python 3.11+, Git and an editor. If an existing virtual environment points
to a removed interpreter, create a new environment. Clone the repository:

```bash
git clone https://github.com/TrueLatone/budget-companion.git
cd budget-companion
python -m venv .venv
```

Activate on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Activate on Linux/macOS:

```bash
source .venv/bin/activate
```

### 2. Install dependencies and configuration

```bash
python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` only if `.env` does not already exist
(PowerShell: `Copy-Item .env.example .env`; Linux: `cp -n .env.example .env`).
Replace the example `FLASK_SECRET_KEY` with a generated secret, for example from
`python -c "import secrets; print(secrets.token_hex(32))"`.

For first boot, the example uses **local SQLite only**. For PostgreSQL, set
`DATABASE_URL` to the team's authorized database connection string; generic
`postgres://` and `postgresql://` URLs are normalized to the psycopg 3 driver.
`.env` must never be committed. For HTTPS deployment, disable debug mode and set
`SESSION_COOKIE_SECURE=true`.

For the Supabase test project, copy its **Direct** URI when IPv6 is reachable or
its **Session pooler** URI on an IPv4-only network. Use port `5432` for
Flask-Migrate and the verification harness. Percent-encode the password component
and set `sslmode=verify-full` with the project CA. Keep these values in the local
`.env` or a secret store. See the [KAN-93 connection and test guide](docs/testing/results/build-4/supabase-verification/reproduction.md).

### 3. Migrate and run application

```bash
python -m flask --app app db heads
python -m flask --app app db upgrade
python -m flask --app app run --debug
```

Visit `http://127.0.0.1:5000`. Run migrations against the intended database before
startup; application startup does not create tables or seed financial records.
The candidate has one migration head, `19a01e000005`. The latest revision adds
opt-in email preferences and a delivery ledger. Use disposable SQLite or an
authorized PostgreSQL test database for migration verification. `run-local.cmd` also invokes a bulk schedule
completion command; the explicit commands above provide the reviewed setup path.

### 4. Basic verification

```bash
python -m pytest -q tests
python -m pytest -q tests/test_pa4_integration.py tests/test_migrations.py tests/test_build1_integration.py
```

The suite uses disposable databases. The Build 1 acceptance test also migrates a
fresh file, exercises authenticated forms with CSRF enabled, restarts the factory
against that file and verifies record preservation. It never resets live data.
The normal pytest entry point forces a disposable fallback and disables dotenv
loading. Supabase verification uses the separate KAN-93 harness. For a running
app, `/api/health/database` returns `200` with a connected database or `503` when
unavailable. [Verification report](docs/testing/results/build-4/supabase-verification/README.md)

### PA5 automated testing (KAN-106)

The unit agent runs from the repository root. It collects the suites below, rejects integration fixtures and SQLAlchemy connections, then exports coverage and checks the **80% application statement target**. It returns a nonzero exit code for a failed pytest run or a missed target. Every run needs a new output directory.

| Suite | Unit responsibilities |
| --- | --- |
| `tests/unit/test_unit_accounts.py` | Registration, credentials, profile, notification preferences, period boundaries, session, workspace and health errors |
| `tests/test_budget_rules.py`, `tests/unit/test_unit_planning.py` | Conservation of VND, minimums, ownership, duplicate writes, draft versions and confirmation |
| `tests/unit/test_unit_expenses.py` | Scheduling, check-ins, duplicate handling, transaction limits, calendar and unknown balances |
| `tests/unit/test_unit_dashboard.py` | Observed totals, incomplete history, comparison windows and category shares |
| `tests/unit/test_unit_reminders.py` | Claim handling, opt-in recheck and mocked SMTP acceptance, rejection and uncertain delivery |
| `tests/unit/test_unit_analysis.py`, selected tests in `tests/test_recommendations.py` | UC23–UC26, 80% and 110% thresholds, readiness, feedback, stale decisions and financial immutability |
| `tests/unit/test_unit_views.py` | Individual view functions with Flask request contexts, mocked service calls and redirects |

Pytest parametrization generates the boundary and exception variants. Shared fixtures in `tests/unit/conftest.py` provide transient model objects, a mocked session and an April ledger with ten purchases across five categories. No HTTP server, browser or external delivery is required for the unit run. The selection reuses `UNIT_NAMES` from KAN-102. Keep database and client tests outside `tests/unit/`.

**Reproduce in PowerShell** with the project virtual environment, Git and Python 3.13. The browser step also needs Node.js, npm and the Cypress binary.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements-verified.txt -r tools/recommendations/requirements.txt
$run = ".tmp/pa5-$([guid]::NewGuid().ToString('N'))"
& $py -m tools.unit --output "$run/unit"
if ($LASTEXITCODE -ne 0) { throw "Unit suite or coverage gate failed" }
Get-Content "$run/unit/summary.json"
Import-Csv "$run/unit/components.csv" | Format-Table

# Recommendation regression and Cypress use separate processes and data files.
& $py tools/recommendations/coverage.py regression --output "$run/component"
if ($LASTEXITCODE -ne 0) { throw "Recommendation regression failed" }
npm.cmd --prefix tools/recommendations/cypress ci
Push-Location tools/recommendations/cypress
try { npx.cmd cypress install } finally { Pop-Location }
& $py tools/recommendations/coverage.py system --output "$run/component"
if ($LASTEXITCODE -ne 0) { throw "Cypress failed. Check system/cypress.log" }
Get-Content "$run/component/system/cypress-results.json"
```

The unit agent writes JUnit `results.xml`, `coverage.json`, `coverage.xml`, `html/index.html`, raw `data.coverage`, per-component counts in `components.csv`, entry details in `entries.json`, source hashes in `sources.json` and run metadata in `summary.json`. Open the HTML index to inspect untested lines. The system agent starts its own loopback server with disposable SQLite data. Its coverage includes only Recommendation request handling. Keep the KAN-102 component-only unit/report commands in a separate directory from the application unit agent.

**Execution on 20 December 2026** used `origin/main` at `2dee94125b0e64d9c69076777ef65d00b095af70` (detached HEAD) plus local KAN-106 tests and tooling. Windows 11, Python 3.13.7, pytest 9.2.0, coverage.py 7.18.0, Node.js 26.13.0, Cypress 16.5.0 and Electron Chromium 150.0.7871.250.

| Independent measurement | Passed | Statement | Branch | Function entries including methods |
| --- | ---: | ---: | ---: | ---: |
| Application unit | 283 | 3,344/4,017 (83.25%) | 753/1,146 (65.71%) | 295/366 (80.60%) |
| Recommendation regression | 185 | 563/591 (95.26%) | 199/214 (92.99%) | 49/49 (100%) |
| Recommendation Cypress | 36 | 398/591 (67.34%) | 170/214 (79.44%) | 47/49 (95.92%) |

Application unit **class method coverage is 63/71 (88.73%)**. An entry counts when the first executable body line after any docstring runs. The class method subset includes properties. The wider function count also includes module and nested functions. These are AST-derived entry measures. Statement and branch counts use coverage.py separately across all 57 Python files under `app/`, including import-time definitions. The combined percentage displayed by coverage.py includes branch outcomes and is unsuitable for the statement gate.

The unit run includes 193 new cases, 34 budget rule cases and 56 existing Recommendation cases. Four of the 56 verify the reporting tool itself. Those 56 are also part of the 185 regression tests. The 129 deselected tests run in regression. Cypress executed 36 browser scenarios with zero failed, skipped or pending. Do not add these totals. The historical P1 funding explanation defect (REC-101-01) passed the zero-savings unit retest and REC-S34. No new defect was observed in these three runs. Remaining gaps include Expense views, budget error paths and shared localization. Mocked query and SMTP checks cannot establish database concurrency or real email delivery.

### Email payment reminders

Account Settings has separate controls for Dashboard reminders and email. Email
starts disabled and uses the registered address and the language shown when
notification preferences were saved. The scheduler sends a digest of upcoming
unpaid scheduled bills across owned months within the inclusive Vietnam D+0–D+3 window.

Configure `PAYMENT_REMINDERS_*` from `.env.example`, migrate the database and run
`python -m flask --app app send-payment-reminders` from a separate scheduled
process. The proposed daily schedule is **08:00 Asia/Ho_Chi_Minh**. See the
[KAN-94 runbook](docs/testing/results/build-4/integration-acceptance/kan-94-scheduler.md).

## Current implementation status

| Area | Status | Available behavior / boundary |
|---|---|---|
| Accounts and months | Core available | Register/login/logout, profile and notification settings, owned UUID periods, new-period 1,000-VND planning increments, funds locked after generating plans |
| Budget (KAN-21/KAN-71/KAN-83) | Core verified | Suggested/custom entries, three plans, optional savings target, prior-month expense reuse, MANUAL draft, immutable confirmation and atomic scheduling |
| Expenses (KAN-23/KAN-84) | Core verified with UI limitations | Day, Month and Year views, payment controls, optional impact scope, repeat-safe check-in and filterable History. Explicit History date ranges can span owned months. |
| Recommendations (KAN-27/KAN-59) | Partial product scope | F18 10/3/30/80% gates; incomplete records reported/excluded; sufficient valid evidence can personalize; ACCEPT changes status only |
| Workspace and Dashboard (KAN-25/KAN-73/KAN-92) | UC22, UC30 and UC31 core verified | Owned periods, categories, trends, same-period comparison, Day/Month progress, funding differences and upcoming payment reminders |
| EN/VI | Partial | Shared navigation, Dashboard and Budget translated; some Expense/Recommendation/validation prose remains mixed |
| Prototype examples | Illustrative only | Suggested expense estimates start blank; optional meals subdivide Food without extra records; no live financial localStorage/ui_demo |
| Later functions | Planned or out of scope | Funds additions, automatic reallocation, proactive budget alerts, LLM advice, bank integration and Help |

Available:
- `GET /` — landing page.
- `GET /api/health` — application process health.
- `GET /api/health/database` — database connectivity.
- `/register`, `/login`, `/logout`, `/account` — basic session authentication.
- `/budget-periods` — calendar-month setup and selection.
- `/budget` — authenticated monthly expense setup, generated plans and confirmation (KAN-21).
- `/expenses`, `/expenses/history` — authenticated scheduling, spending, check-ins and history (KAN-23).
- `/recommendations` — authenticated spending analysis, F18 completeness and read-only guidance (KAN-27).
- `/dashboard` — authenticated monthly overview, real spending, savings, check-in completeness and owned recent transactions (KAN-25).

Budget Planning persists UUID-linked plans and integer VND allocations in the
shared database. Open **Plan budget** from a budget month to begin. See the
[KAN-21 integration contract](docs/architecture/components/kan21-budget-planning.md) for rules and the
Expense Planning handoff.

Select suggested expenses, enter amounts, and optionally add a custom expense.
**Generate three plans** saves the entries and opens the plan comparison.
See the [earlier Budget parity audit](docs/architecture/components/budget-core-parity.md) for background.

UC10 includes UC11. Confirmation creates the initial spending schedule and opens Expense Planning
for the selected month. Record purchases or explicitly confirm **NO_EXPENSE**.
Repeat confirmation preserves task IDs and recorded activity; a scheduling
failure rolls back confirmation. The explicit schedule POST remains available
for verification/completion of legacy confirmed months. See the
[current API contract](docs/architecture/api-contracts.md) for the approved behavior.

Confirming a plan now opens its Expense month with explicit schedule-state
guidance. Daily expenses appear in the calendar/month list; weekly/monthly
periods and bill due dates remain visible without duplicating allocations.
See the [Expense Calendar diagnosis and repair](docs/architecture/components/expense-calendar-integration.md).

Open **Spending analysis** after recording real expenses. KAN-27 preserves F18's
10-transaction / 3-category / 30-day / 80% thresholds and explains insufficient
data with baseline guidance. Eligible comparisons use completed scheduled periods.
Guidance can be saved or dismissed; financial ACCEPT adjustments are disabled.
Invalid transactions still appear in completeness issues and its denominator;
other readiness gates must pass. F19 reliable month-end totals have stricter
completion rules than personalized readiness. See the
[current API contract](docs/architecture/api-contracts.md); older integration reports retain
their historical context.

The [KAN-25 Workspace integration](docs/architecture/components/kan25-workspace-dashboard.md) preserves
the responsive design across Dashboard → Budget → Expenses → Recommendations.
Each link carries the selected owned Budget Month. The Dashboard distinguishes
confirmed allocations, planned savings, observed spending and an unknown remaining balance.
No financial localStorage prototype or ui_demo data is used by live pages.

## Project documentation

Start with the [documentation index](docs/README.md) for the v1.2 requirements,
architecture and revision history. The [testing guide](docs/testing/README.md)
links the PA4 templates and Build 3 component workspaces for execution, results,
defects and reviewed evidence. Official academic artifacts are maintained
separately in restricted project storage. See the [pytest guide](tests/README.md) for the automated suite.

- [Architecture](docs/architecture/architecture.md)
- [Database design](docs/architecture/database-design.md)
- [Entity dictionary](docs/architecture/entity-dictionary.md)
- [API contracts — implemented routes and separate proposals](docs/architecture/api-contracts.md)
- [Build 1 verification and limitations](docs/build1-verification.md)
- [Build 2 retrospective](docs/build2-retrospective.md)
- [Build 3 verification and limitations](docs/build3-verification.md)
- [PA4 component testing scope](docs/pa4-test-coverage-matrix.md)
- [Changelog](CHANGELOG.md)
- [Architecture Decision](docs/decisions/tech_stack.md)
- [Team contribution rules](CONTRIBUTING.md)

## Functional scope

The integrated candidate supports monthly budget setup, P0 mandatory bills, P1 essentials, P2
flexible spending, manual expense/check-in, plan versus observed actual and
rule-based guidance. Unknown is not zero. Planned savings are not verified bank
savings, and available funds are user-entered funding rather than a bank balance.
The Dashboard also compares equivalent periods across months. Shared-living
expenses remain later work.

## Team ownership

See `CONTRIBUTING.md`. Integrate via Jira tickets and code-reviewed Pull Requests.

## Key dates

- 18/10/2026: Vision & Project Plan v1.0.
- 20/10/2026: KAN-14 repository setup.
- 31/10/2026: Integration deadline.
- 03/11/2026: Build 1 integrated through PR #7.
- 15/11/2026: Core Alpha planned milestone, documented retrospectively.
- 26/11/2026: Build 3 candidate verified; review/Release pending.
- 29/11/2026: PA4 due; Beta planned.
- 13/12/2026: Final product (planned).
