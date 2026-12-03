# Budget Companion Build 4

KAN-83 delivers the Budget Planning code. KAN-88 records the system test plan, cases, results and evidence.

## Run on Windows PowerShell

Open PowerShell in the extracted `KAN-83` folder. Use Python 3.12 and run `.\run-local.cmd`. The launcher uses `py -3.12` when available, or `python` on PATH if it is Python 3.12. It installs the verified dependencies, migrates local SQLite and starts Flask. The equivalent manual setup follows. If `py -3.12` is unavailable, run `python --version` and use `python -m venv .venv` on the first line only if it reports Python 3.12.

```powershell
py -3.12 -m venv .venv
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -r requirements-verified.txt
$env:FLASK_SECRET_KEY = & $python -c "import secrets; print(secrets.token_hex(32))"
$env:DATABASE_URL = 'sqlite:///budget_companion_dev.db'
& $python -m flask --app app db upgrade
& $python -m flask --app app complete-schedules
& $python -m flask --app app run
```

Open **http://127.0.0.1:5000**. Register a disposable test account. Use the same PowerShell session to restart Flask so the local settings remain available. The existing `run-local.cmd` also starts the app with SQLite.

## Try Budget Planning from the interface

1. In **Budget Months**, create two consecutive months with 7,000,000 VND and 6,000,000 VND. Open the earlier month with **View budget**.
2. In the earlier month enter Rent 2,000,000 VND, Electricity 300,000 VND, Water 200,000 VND and a Food minimum of 1,200,000 VND. Set Rent's due day to 5. Mark Rent and Food to repeat. Uncheck Transportation and leave Internet unchecked. Optionally add Cinema as a weekly P2 expense.
3. Expand **Monthly savings target**. Enter 2,500,000 VND and select **Generate three plans**. Review the proposals or use **Customize**, then select **Confirm saved plan** once. Expense Planning opens with the generated schedule.
4. Return to **Budget Months → View budget** for the confirmed month. Choose **View original schedule** to see Day, Week and Month. Use **Open calendar / check-in** to reach the live Expense Planning view. These links are available to the owner on a confirmed month.
5. Open the empty following month. Choose **Copy all expenses** or **Use recurring expenses only**. Use a fresh account or a separate pair of consecutive months to try the second mode. A recurring-only copy may leave required P0 items to fill before generating plans.

## Rerun pytest

Use another PowerShell window from the extracted folder while the dev server is running.

```powershell
$python = '.\.venv\Scripts\python.exe'
New-Item -ItemType Directory -Force .\instance\retest | Out-Null
& $python -m pytest -q --tb=short --disable-warnings --junitxml=instance/retest/pytest-full.xml tests | Tee-Object .\instance\retest\pytest-full.log
```

The reference run passed 657 pytest nodes. For a separate HTTP schedule and check-in check, run `& $python -X utf8 -m tools.check_budget_handoff`. The packaged code supports a local SQLite run and uses test data for the verification commands.

## Recreate the UI screenshots

The [Build 4 evidence index](docs/testing/results/build-4/budget-planning/evidence/README.md) links the captured screenshots. To reproduce them, install Node.js and run these commands in PowerShell from `KAN-83` while using a separate window for the fixture server.

```powershell
npm.cmd ci --prefix .\tools\budget-browser
npx.cmd --prefix .\tools\budget-browser playwright install chromium
& .\.venv\Scripts\python.exe .\tools\budget-browser\fixture.py
```

In a second PowerShell window from `KAN-83` run the browser checks. They use a temporary migrated SQLite database, synthetic accounts and user-facing controls.

```powershell
$env:BUDGET_PYTHON = (Resolve-Path '.\.venv\Scripts\python.exe').Path
$env:BUDGET_BROWSER_PROOF = Join-Path $PWD 'instance\retest\screenshots'
node .\tools\budget-browser\check.cjs
```

See the [repository documentation](docs/README.md), [Build 4 verification](docs/build4-verification.md), and [Budget Planning cases and results](docs/testing/results/build-4/budget-planning/README.md). The v1.4 Validation Scenarios document and KAN-88 submission workbook and evidence are provided alongside this code package.
