# Budget Companion — shared PA5 baseline

A Flask budgeting workspace for students: owned accounts/months, integer-VND
Saving/Balanced/Lifestyle budgets, expenses and Smart Check-in, History, Dashboard,
opt-in reminders and explainable financially read-only Recommendation rules.
Recommendation/review metadata can be saved; confirmed financial records are not
automatically rewritten by guidance. The integrated candidate includes F14 pattern
analysis, F15 qualified-history forecasting, F20 feedback-based follow-up timing
and F32 preference-controlled spending alerts. Eligibility and limitations are in
[financial intelligence](docs/requirements/financial-intelligence.md).

This candidate extends the accepted baseline identified in
[BASELINE-IDENTITY.json](BASELINE-IDENTITY.json), preserving public teammate ancestry
and the reviewed financial-intelligence PR. It excludes protected local runtime
settings and private reports from source publication. The original
sealed PA5 submission stays separate and unchanged. This is an existing Git repo;
there is no need to initialize an archive-import repository.

## Local setup

Use Python **3.12.12** for accepted-environment reproduction. From this repository
root in PowerShell:

```powershell
py -3.12 -m venv .venv
$py = (Resolve-Path '.venv/Scripts/python.exe').Path
& $py -m pip install -r requirements-verified.txt -r tools/recommendations/requirements.txt
$env:PYTHON_DOTENV_DISABLED = '1'
$env:FLASK_DEBUG = '0'
$env:FLASK_SECRET_KEY = & $py -c "import secrets; print(secrets.token_hex(32))"
$env:DATABASE_URL = 'sqlite:///budget_companion_dev.db'
& $py -m flask --app app db upgrade
& $py -m flask --app app run --host 127.0.0.1 --port 5000
```

On POSIX create/activate a Python3.12 virtual environment, install the same two
manifests, set the same environment values and run the same Flask commands.
Generate your own private secret and use new disposable local data. Register a
synthetic account in the app. Ordinary styled pages use the app-declared Bootstrap
CDN; configure your local internet access as needed. No real database is required
for development/tests. The safe `.env.example` contains no working secret.

`wsgi.py` is the existing production entry and requires separately authorized
PostgreSQL, verified TLS/CA and trusted-host settings. Local SQLite setup uses
`--app app`. Runtime startup does not create/migrate a remote schema. Do not copy
personal runtime settings or production accounts into this source repository.

## Existing test agents

The accepted system environment used Node24.11.1, Cypress15.21.2 and Chrome159.
Keep the pinned manifests and use an absolute Python path. From the source root:

```powershell
$py = (Resolve-Path '.venv/Scripts/python.exe').Path
& $py -m tools.unit --output instance/unit-NEW
npm.cmd ci --prefix tools/system-tests
$env:BUDGET_PYTHON = $py
$env:BUDGET_E2E_OUTPUT = 'instance/system-NEW'
npm.cmd run test:e2e --prefix tools/system-tests
```

Use new output directories. Clear `BUDGET_E2E_SUITE` and `BUDGET_E2E_SPEC` when
running both complete suites; filtered runs do not establish full coverage.
On POSIX use `npm` and the absolute virtualenv Python path. Agents require Git
provenance. Unit tests block database connections and use authored/parameterized
cases; the runner does not rewrite tests autonomously at runtime. System fixtures
use guarded disposable SQLite and loopback-only test routes. No dependency caches,
credentials or raw results are shipped here. Test output belongs in ignored local
directories; review/sanitize evidence before sharing it.

## Recorded evidence and limits

Previously recorded unchanged-input evidence: **283 isolated unit passes**, unit
statements **82.36%**, function entries80.00%, branches65.14%; **226/226 Cypress**
with at least5 passes per31UC; Python system startup+requests **85.12%**, browser
JavaScript **88.59%**; request-only Python **53.81%** diagnostic. Python function
entries use an AST first-body-line approximation. Historical owner83.25% is a
different source measurement. These are carried source-equivalent results, not
newly executed tests on this branch. Raw exports remain with the protected
submission/evidence outside this public source tree.

The functional workbook has211 recorded PASS results (one new accepted exact-design
retest plus210 historical results retaining acceptance limits);28 supporting checks
are separate. Three defects remain open. Automated feature credit is27/38 full
Vision=71.05%; proposed27/31 delivery=87.10% lacks established scope approval.
These counts describe the historical accepted baseline. F14/F15/F20/F32 now have
implementation and additional assertions; current acceptance requires the final
candidate's own execution reports. No full-compliance or defect-free claim is made.

The final integration candidate preserves the accepted source and sealed package
as fallbacks. BASELINE-IDENTITY and the public manifest identify the earlier shared
baseline; they do not identify the enhanced candidate. Fresh reports identify their
exact tested Git revision. PERF01 batching retains the existing owner, confirmed
task, date and category validators; no database migration is required.

[Baseline/publication notes](docs/SHARED-BASELINE.md),
[UC index](docs/requirements/use-case-index.md),
[feature requirements](docs/requirements/functional-requirements.md),
[system runner details](tools/system-tests/README.md).
