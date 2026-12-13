# KAN-94 Render Free staging handoff · 12 December 2026

Render Free and a separate Supabase staging project are approved for this handoff. The published candidate is under review in [PR #35](https://github.com/TrueLatone/budget-companion/pull/35). The application candidate reviewed at c707b580cfbea95e8d36c592d519edbc9a91890c retains its local evidence. The new handoff adds operator tools and verification for the cold-start path. The staging project, deployment URL, and cloud smoke evidence are pending.

## 1. Create and identify the database

1. In Supabase, confirm Free project capacity before creating **budget-companion-staging**. Open the dashboard for that new project and compare its project reference with the KAN-93 project in the dashboard. Continue only after confirming the references differ.
2. Open **Connect → Session pooler**, record its exact hostname and the new project reference, and confirm port **5432** and database **postgres**. The shared pooler hostname is used by multiple projects. The project-qualified login selects the tenant. Keep that suffix on all local and Render login values. [Supabase Free project quota](https://supabase.com/docs/guides/platform/billing-on-supabase#free-plan) ? [Supabase connection modes](https://supabase.com/docs/guides/database/connecting-to-postgres)
3. Download the project's PostgreSQL CA in **Database → Settings → SSL Configuration**. Enable SSL enforcement on the new staging project and allow the project to reconnect. The client must use verify-full with the supplied CA. The verifier also requires TLS on the pooler-to-PostgreSQL leg through pg_stat_ssl. Client TLS alone cannot establish that the second leg is secure. [Supabase SSL enforcement](https://supabase.com/docs/guides/platform/ssl-enforcement) · [Supavisor backend TLS](https://supabase.com/kb/troubleshooting/pg_stat_ssl-shows-ssl-false-when-connecting-via-the-connection-pooler-59edc3)
4. Turn off **Enable Data API** in the new project's Data API integration overview. The Flask app uses PostgreSQL directly. Record the exposed schema settings and confirm Data API is disabled. Preserve managed schemas and roles. [Supabase Data API controls](https://supabase.com/docs/guides/api/securing-your-api)

## 2. Configure the local operator checkout

Run from the feature branch root. The example and the prepared local settings file contain no passwords. Use the ignored directory for settings, the project CA, and raw staging evidence. Provide database passwords through hidden prompts. The development .env stays outside this workflow.

~~~powershell
New-Item -ItemType Directory -Force instance/kan94-staging | Out-Null
if (!(Test-Path 'instance/kan94-staging/settings.json')) {
    Copy-Item -LiteralPath tools/deployment/staging.example.json -Destination instance/kan94-staging/settings.json
}
git check-ignore instance/kan94-staging/settings.json
python -m pip install -r requirements-production.txt
~~~

Edit **instance/kan94-staging/settings.json** as follows.

| Field | Value |
| --- | --- |
| project_name | budget-companion-staging |
| project_ref | The exact reference verified in step 1 |
| pooler_hostname | The exact shared Session pooler DNS hostname |
| ca_file | postgres-ca.crt, relative to settings.json |

Save the downloaded CA to **instance/kan94-staging/postgres-ca.crt** in PEM format. Enter the confirmed reference separately, then inspect the project as its staging database owner. The verifier will prompt for the staging owner password and check the connected database, current and session role, default schema and backend TLS.

~~~powershell
$StagingConfig = 'instance/kan94-staging/settings.json'
$VerifiedRef = Read-Host 'Enter the separately verified staging project reference'
python -m tools.deployment.staging_db --config $StagingConfig --confirm-project $VerifiedRef inspect --role owner
~~~

Continue after the expected identity checks and an empty application catalog. Never reuse a password from the KAN-93 project.

## 3. Provision and verify roles

Use a PostgreSQL psql client from the operator machine. Set these variables in a dedicated PowerShell session after the verifier accepts the owner target. The owner connects through the verified Session pooler as postgres.PROJECT_REF. Clear inherited libpq overrides in that shell before setting these explicit values.

~~~powershell
$s = Get-Content -LiteralPath $StagingConfig -Raw | ConvertFrom-Json
if ($s.project_ref -ne $VerifiedRef) { throw 'The staging reference does not match.' }
Get-ChildItem Env:PG* | ForEach-Object { Remove-Item -LiteralPath ("Env:" + $_.Name) }
$env:PGHOST = $s.pooler_hostname
$env:PGPORT = '5432'
$env:PGDATABASE = 'postgres'
$env:PGUSER = "postgres.$VerifiedRef"
$env:PGSSLMODE = 'verify-full'
$env:PGGSSENCMODE = 'disable'
$env:PGSSLROOTCERT = (Resolve-Path 'instance/kan94-staging/postgres-ca.crt').Path
psql -X -W -v ON_ERROR_STOP=1
~~~

In psql, check the TLS connection and the actual backend again before role changes.

~~~sql
\conninfo
SELECT current_database(), current_user, session_user, current_schema(),
       ssl, version
FROM pg_stat_ssl WHERE pid = pg_backend_pid();
~~~

On this new authorized project, create dedicated roles and set two distinct strong passwords through the psql password prompts. If a role name is already present, inspect its attributes, memberships and grants before deciding how to proceed.

~~~sql
BEGIN;
CREATE ROLE bc_migrator LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE bc_runtime LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
GRANT CONNECT ON DATABASE postgres TO bc_migrator, bc_runtime;
GRANT USAGE, CREATE ON SCHEMA public TO bc_migrator;
GRANT USAGE ON SCHEMA public TO bc_runtime;
COMMIT;
\password bc_migrator
\password bc_runtime
\q
~~~

Inspect again with the actual migration login. Review both global and public creator-specific table and sequence defaults in the output. The migration role should own the objects it creates, with no other default grantees. If there is an existing project-specific default, determine the creator and source and obtain a scope-specific correction before migrating. The previous KAN-93 grants are historical evidence and do not determine this project's ACLs.

~~~powershell
python -m tools.deployment.staging_db --config $StagingConfig --confirm-project $VerifiedRef inspect --role migrator
~~~

## 4. Migrate once and finish the database audit

After the actual role and defaults pass, run the first migration before creating or starting the Render service. The tool uses the dedicated login, sends the DSN only to the local Flask subprocess, and protects this command from overlapping operator runs. It requires an empty app catalog, checks the one Alembic head, applies the migration and runs current and check, then verifies ownership and effective grants. If it fails after upgrade, inspect the stage reached before taking another action.

~~~powershell
python -m tools.deployment.staging_db --config $StagingConfig --confirm-project $VerifiedRef migrate
~~~

Reconnect psql on the same staging endpoint as the migration login. Set PGUSER to bc_migrator.PROJECT_REF and verify current_user again. Run the explicit [runtime DML grants and readback](database-deployment-verification.md#runtime-grant-allowlist) with \set runtime_role bc_runtime. The runtime role receives only schema USAGE and SELECT, INSERT, UPDATE, DELETE on the 14 application tables. The existing schema uses UUID keys and needs no application sequence grants. Keep Alembic and DDL privileges with the migration role. Verify both actual roles after grants.

~~~powershell
python -m tools.deployment.staging_db --config $StagingConfig --confirm-project $VerifiedRef inspect --role migrator
python -m tools.deployment.staging_db --config $StagingConfig --confirm-project $VerifiedRef inspect --role runtime
~~~

The audit checks PUBLIC, anon, authenticated, service_role and authenticator effective table privileges when those roles exist. If it finds an unexpected grant or sequence, use the [read-only ACL queries](database-deployment-verification.md#approved-staging-database-setup) to diagnose the actual staging objects before making scoped changes. Keep the Data API dashboard evidence with the DB audit. In Database Settings, record actual Session pooler limits and observed backend usage. Budget two slots per web process, four if revisions overlap, and two during the operator migration for the lock and the Alembic process. Keep headroom for verification and dashboard sessions.

## 5. Configure the Render Free web service

Use **New → Web Service** with the GitHub branch below. The [manifest](../../../../../render.yaml) describes exactly one free web service and no databases, cron services or jobs. Apply the runtime credentials only after the database gate passes.

| Dashboard setting | Exact value |
| --- | --- |
| Repository | TrueLatone/budget-companion |
| Branch | feature/KAN-94-build4-deployment |
| Service name | budget-companion-build4, or an available Free service name |
| Root directory | Blank, meaning repository root |
| Runtime / instance type | Python / Free |
| Python version | PYTHON_VERSION=3.12.12 |
| Build command | python -m pip install -r requirements-production.txt |
| Start command | gunicorn -c gunicorn.conf.py wsgi:app |
| Health check path | /api/health/database |
| Auto-deploy | Off |
| Pre-deploy command | Blank. Migrations run in the approved local operator session. |

**Secrets.** Set a stable random FLASK_SECRET_KEY of at least 32 characters, and set DATABASE_URL to the verified runtime login only. A Blueprint generates the Flask key. In manual Dashboard setup, generate and store it in your password manager or Render's secret store. The runtime URI format is shown below using placeholders. Percent-encode the password locally if needed. No query string is accepted.

~~~text
postgresql://bc_runtime.<PROJECT-REF>:<RUNTIME-PASSWORD>@<SESSION-POOLER-HOST>:5432/postgres
~~~

**Configuration.** Set FLASK_SKIP_DOTENV=1, FLASK_DEBUG=0 and DATABASE_SSL_ROOT_CERT=/etc/secrets/postgres-ca.crt. Add **Secret File → postgres-ca.crt** containing the staging project's CA PEM, with no private key. Render mounts it at the Linux path above. Leave APP_TRUSTED_HOSTS unset on the default Render domain so the app uses RENDER_EXTERNAL_HOSTNAME. If an approved custom hostname is used, explicitly allow both that exact hostname and the Render hostname. Leave PORT to Render. The app assumes HTTPS at the managed ingress, checks Host, forces Secure/HttpOnly/SameSite=Lax cookies, and ignores forwarded environment scheme and host values from clients. Gunicorn listens on the platform port with forwarded-header trust disabled.

**Free plan behavior.** Render spins down after 15 minutes idle and typically wakes in about a minute. Free web has no pre-deploy command or shell access. Outbound SMTP 465 and 587 are blocked, and Render cron is a separately billed service. The staging manifest enables neither SMTP nor cron. Confirm the selected resource is Free and within included usage before saving. [Render Free](https://render.com/docs/free) · [Pre-deploy availability](https://render.com/docs/deploys#pre-deploy-command) · [Secret files](https://render.com/docs/configure-environment-variables#secret-files) · [Health check host](https://render.com/docs/health-checks) · [Render cron billing](https://render.com/docs/cronjobs#compute-plans-and-billing)

## 6. Deploy and verify

Choose **Manual Deploy → Deploy a specific commit** for the approved PR revision. Check the Deploys page for that exact full SHA and verify it against GitHub. Save the commit, UTC timestamp, successful build, Gunicorn startup and healthy service from the Deploys page and sanitized logs. The smoke runner records the revision supplied by the operator, so provider SHA evidence is required alongside the runner results.

Run on the public staging HTTPS origin with Playwright and no custom HTTPS CA argument. Each run creates fresh synthetic accounts. Reserve one directory per execution. Progress by default waits up to 180 seconds for liveness after an idle wake and retries only the read-only liveness probe. The runner then probes database readiness and exercises HTTP and browser workflows. Persistent startup faults or unexpected liveness values fail, and failed workflow requests are recorded without retrying mutations.

~~~powershell
python -m pip install playwright
python -m playwright install chromium
$RenderUrl = Read-Host 'Exact live https:// hostname from Render'
$DeployedSha = Read-Host 'Full deployed commit SHA verified in Render'
$RunFolder = "instance/kan94-staging/runs/$(Get-Date -Format 'yyyyMMdd-HHmmss')"
python tools/deployment/smoke.py --base-url $RenderUrl --revision $DeployedSha --environment staging --cold-start-timeout 180 --results "$RunFolder/smoke.csv" --browser --screenshots "$RunFolder/screenshots" --manual-restart
~~~

For DEP-15, the runner pauses after synthetic data is written. Use **Manual Deploy → Restart service** in Render. Wait for the same commit to show Live and for the prior Gunicorn master to shut down in the Render logs. Preserve the restart event, then type `restarted` in the runner. It rechecks both health routes and verifies that the same signed session and persisted expense total survive. If restart permission or availability is pending, omit --manual-restart and record DEP-15 as NOT RUN. Report staging results, provider logs, screenshots and observed cold start separately from the prior local production matrix.

## 7. Deferred delivery

Keep the existing SMTP implementation and scheduler off. A later external one-shot can run on an approved SMTP-capable Linux machine with this pinned application revision, the staging runtime connection, verified TLS and an authorized sender and synthetic inbox. Before any real command, confirm that only the approved synthetic account is eligible and opted in. The one-shot command is python -m flask --app wsgi:app send-payment-reminders. Record provider acceptance, inbox receipt, and same-day behavior before requesting recurring activation. The proposed schedule remains 08:00 Asia/Ho_Chi_Minh, or 01:00 UTC. [Scheduler handoff](scheduler-verification.md)

[Local staging-tool rehearsal](staging-handoff-verification.md)
