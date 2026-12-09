# Reproduction

Use the authorized Supabase test project’s **Connect** panel. On an IPv6-capable
network choose Direct. On an IPv4-only network use **Session pooler** on port
5432. Transaction pooler mode is intended for different workloads and is outside
this harness. Copy the exact project host and username into the ignored local
`.env`. URL-encode the password component once, for example `@` becomes `%40`,
and leave the URI separators intact. Supply the project CA through `sslrootcert`
or the harness option `--ca-file`. [Supabase connection guide](https://supabase.com/docs/guides/database/connecting-to-postgres)

For this Session pooler retest, the official CA linked in Supabase's docs was
downloaded to a temporary local path and passed as `--ca-file`. A fresh Flask
process reloads the dotenv configuration. [Supabase CA download reference](https://supabase.com/docs/guides/integrations/build-a-supabase-oauth-integration/database-token-access-for-trusted-partners#step-4-connect)

Placeholder only:

```dotenv
DATABASE_URL=postgresql://<test-role>:<encoded-password>@<host-from-connect-panel>:5432/postgres?sslmode=verify-full&sslrootcert=<encoded-local-ca-path>
```

From the repository root:

```powershell
python tools/kan93/verify.py --output instance/kan93-probe --ca-file '<local-ca-path>'
```

Match the printed target fingerprint to the authorized project. Record both
Dashboard exposure settings and review effective PostgreSQL table privileges
for the migration creator. If the ACL check flags residual grants, inspect the
creator, schema, grantor and grantees before requesting any change. The linked
audit records the exact remediation approved for this test project. For an
empty authorized test database, run the harness after the preflight passes.
[Default privilege audit](default-privilege-remediation.md)

```powershell
python tools/kan93/verify.py --run --confirm-test-fingerprint '<verified-fingerprint>' --ca-file '<local-ca-path>' --output instance/kan93-run
```

The run leaves only its synthetic fixtures. Keep the reported run ID for
handoff. For a fresh rerun use a separate empty authorized database. A team
member may review or remove their own fixture set through the owned workflow
after recording IDs and confirming dependencies. Avoid database-wide cleanup.

For explicit Flask checks after verifying the target, run
`python -m flask --app app db heads`, `db current`, `db upgrade`, and `db current`
with `--app app` on each Flask invocation. Start the configured test application
on loopback with `python -m flask --app app run` and visit `/api/health/database`.
Run the ordinary suite with `python -m pytest -q tests`. It forces a disposable
fallback and disables `.env` loading. To exercise PostgreSQL locally, the
verification harness accepts `--local-port` and a dedicated empty `--local-db`
starting with `kan93_` in a disposable loopback cluster with role `kan92`.
