# Build 4 staging runbook

For the approved Render Free procedure, follow the [Render staging handoff](render-staging-handoff.md).

## Release input

Use the reviewed KAN-94 branch at the exact commit approved for staging. Verify the branch and tree with Git and follow the [database preflight](database-deployment-verification.md) before sending writes. Use a separate staging Supabase project and a reviewed runtime role. The KAN-93 project remains the shared test environment. Keep a pre-rollout backup or snapshot as supported by the staging plan.

## Common build, migration and start

Linux, CPython 3.12.12, Gunicorn 27.0.1. The production dependency file constrains the Flask stack to the verified versions in the repository. Run commands from the repository root.

~~~sh
python -m pip install -r requirements-production.txt
export FLASK_SKIP_DOTENV=1 FLASK_DEBUG=0
# With the authorized migration-role URI and the deployment CA already in the environment:
python -m flask --app wsgi:app db heads
python -m flask --app wsgi:app db current
python -m flask --app wsgi:app db upgrade
python -m flask --app wsgi:app db current
python -m flask --app wsgi:app db check
# In the web service, use the runtime-role URI instead:
gunicorn -c gunicorn.conf.py wsgi:app
~~~

The operator can run the same migration CLI from PowerShell. After providing the approved migration credentials and certificate through the operator environment, run:

~~~powershell
$env:FLASK_SKIP_DOTENV = '1'
$env:FLASK_DEBUG = '0'
python -m pip install -r requirements-production.txt
python -m flask --app wsgi:app db heads
python -m flask --app wsgi:app db current
python -m flask --app wsgi:app db upgrade
python -m flask --app wsgi:app db current
python -m flask --app wsgi:app db check
~~~

Run the migration from one operator session, once per promoted revision. Verify grants after migration, then deploy the reviewed commit. The hosting ingress terminates TLS and the app port is reachable only through that ingress. The health endpoints use HTTP 200 for liveness and healthy PostgreSQL readiness. The database endpoint returns a generic 503 when its connection fails. [Environment configuration](environment-configuration.md)

## Render Free setup

1. Approve and make the exact KAN-94 revision available on GitHub. Select that branch in **New → Blueprint**, review [render.yaml](../../../../../render.yaml) and confirm that its only resource is a Free web service. Keep auto-deploys off. Alternatively use **New → Web Service**, select Free, and enter the same build, start, Python version and health path from the manifest.
2. Before the first successful deploy, complete the operator migration and grants. In the service environment set the runtime-role DATABASE_URL, keep the generated Flask secret, and add the verified database CA as Secret File **postgres-ca.crt**. On the Render default domain the app uses the injected hostname. For a custom domain set APP_TRUSTED_HOSTS to the onrender hostname and each explicitly authorized custom hostname.
3. Manually deploy the reviewed revision. Record the commit in the deploy details, install/build status, WSGI startup and readiness. Copy the real staging HTTPS origin from Render. The health check path is /api/health/database.
4. Run the public smoke below. Schedule the demo with enough time to wake the Free instance. Preserve the provider deployment details, sanitized logs and synthetic screenshots in a separate staging evidence folder. [Blueprint settings](https://render.com/docs/blueprint-spec) · [Deployment modes](https://render.com/docs/deploys) · [Health check host header](https://render.com/docs/health-checks)

## Railway Free fallback

1. Open the approved project, choose GitHub Repo and the authorized branch. Check the workspace Free usage budget before enabling deploys. Set RAILPACK_INSTALL_CMD to the common install command and Python to 3.12.12 (Railpack variable RAILPACK_PYTHON_VERSION). Generate an HTTPS domain under Networking. Set APP_TRUSTED_HOSTS to that exact hostname followed by healthcheck.railway.app, separated by a comma. Set the readiness path to /api/health/database.
2. Add the production variables from [Environment configuration](environment-configuration.md). Store the CA PEM as a multiline DATABASE_CA_PEM variable and set DATABASE_SSL_ROOT_CERT=/tmp/postgres-ca.crt. Use this custom start command. Preserve the operator-only migration role.
3. Deploy the exact reviewed commit after the operator migration. Use the generated HTTPS domain for smoke and collect the same evidence. The health check gates deploy startup. [Railway health checks](https://docs.railway.com/deployments/healthchecks) · [Railway build/start settings](https://docs.railway.com/builds/build-and-start-commands)

~~~sh
sh -c 'umask 077; printf "%s\n" "$DATABASE_CA_PEM" > "$DATABASE_SSL_ROOT_CERT" || exit 1; exec gunicorn -c gunicorn.conf.py wsgi:app'
~~~

## Smoke and recovery

~~~sh
python -m pip install playwright
python -m playwright install chromium
python tools/deployment/smoke.py --base-url "$APP_BASE_URL" --revision "$DEPLOYED_GIT_SHA" \
  --environment staging --results staging-smoke.csv --browser --screenshots staging-evidence
~~~

Set APP_BASE_URL and DEPLOYED_GIT_SHA to the values from the actual hosting deployment. The runner creates isolated synthetic accounts and changes only their own test records. Run it in staging after authorization. DEP-15 runs only if an approved restart command is supplied as the final --restart-command argument. Use the browser executable option for an already installed Chromium browser. Keep debug traces, cookies and provider credentials out of attached evidence.

If deployment fails before promotion, keep the previous verified deployment active. For an application rollback, use the host's prior deployment/revision and retain the migrated schema while it remains backward compatible. If an incompatible schema change applies, pause writes and reminders and restore an approved backup or use a reviewed forward fix. Recheck deployed head and both health endpoints, then rerun smoke. [Database verification](database-deployment-verification.md) · [Reminder recovery](scheduler-verification.md)
