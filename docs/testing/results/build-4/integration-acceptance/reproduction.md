# KAN-92 reproduction

From the repository root in a Python 3.11+ environment, install the repository
requirements and target a disposable database. For PowerShell:

```powershell
python -m pip install -r requirements-verified.txt
$env:DATABASE_URL = 'sqlite://'
python -m pytest -v -ra tests --junitxml=docs/testing/results/build-4/integration-acceptance/automated/pytest-full.xml
python -m pytest -v tests/test_email_payment_reminders.py tests/test_dashboard_payment_reminders.py tests/test_migrations.py tests/test_build1_integration.py
```

The archived full run used `pytest-xdist` in the temporary test environment.
Add `-n 6` to the full pytest command to reproduce that configuration.
The [final review](final-review.md) ran pytest in a clean Git archive of the
implementation and regression commits. It used a separate archive of the
baseline for `python -m pytest --collect-only -q tests` and compared the two
node-ID lists with the final JUnit results.

The pytest cases use synthetic accounts and mocked transport. SQLite migration
tests use temporary files, and the PostgreSQL SQL-generation test compiles DDL
without opening a database connection. SQLite needs `RETURNING` support
(SQLite 3.35 or newer) for the delivery claim statement.

For a real SMTP protocol capture entirely on loopback, install Playwright and
`aiosmtpd` in the test environment and make the repository's pinned Bootstrap
5.3.3 `dist` directory available. Use the installed Chrome executable:

```powershell
python -m pip install playwright aiosmtpd
python tools/kan92/capture_reminders.py --chrome 'C:/Program Files/Google/Chrome/Application/chrome.exe' --bootstrap 'path/to/bootstrap/dist' --output 'docs/testing/results/build-4/integration-acceptance/evidence'
```

The script creates its own temporary migrated SQLite database, starts a
loopback-only Flask server and SMTP capture, and records PNG and raw `.eml`
files. The SMTP handler accepts only the synthetic `example.com` fixture address
and stores the message locally.

For live PostgreSQL migration verification, start a fresh PostgreSQL cluster
bound to `127.0.0.1` on a dedicated test port. Create the local test role `kan92`
and empty databases `kan92_fresh` and `kan92_build4`. With local test
authentication, run `python tools/kan92/verify_postgres.py --port 55492`
with that test port. The script checks that both databases are empty and uses
only the fixed loopback host, test role and database names. It tests schema and
data preservation and runs the delivery command with mocked SMTP. Stop the
cluster after verification.

For scheduler configuration and staging inbox verification, see the
[KAN-94 handoff](kan-94-scheduler.md).
