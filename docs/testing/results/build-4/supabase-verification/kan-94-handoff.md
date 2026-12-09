# KAN-94 database and delivery handoff

The authorized Supabase Session pooler reached the single head `19a01e000005`.
Live schema comparison includes the reminder ledger and the readback confirms
that both app-facing API roles have zero effective privileges on the migrated
tables. For a deployment target, verify its creator-specific defaults and
post-migration grants separately. [Live test-project ACL readback](automated/supabase-live/post-migration-access.json)

For deployment, isolate the production database from testing. Store
`DATABASE_URL` and `FLASK_SECRET_KEY` in the deployment secret store, configure
hostname-verified TLS and set `SESSION_COOKIE_SECURE=true` for HTTPS. Use a
reviewed migration role and run `python -m flask --app app db upgrade` once per
release before starting web instances. Read `db current` and check `/api/health`
and `/api/health/database` afterward. Review the hosted connection limit across
all web workers and the reminder job. Keep `pool_pre_ping` and size the
SQLAlchemy pool and overflow for the approved runtime and connector mode.
Review both TLS legs if using a pooler. The test verified client-to-pooler TLS
with the provider CA and `verify-full`, while `pg_stat_ssl` reported `false`
from the backend. Review project SSL enforcement through the approved
deployment configuration before activation. [Supabase SSL enforcement](https://supabase.com/docs/guides/platform/ssl-enforcement)

After the deployment and external-provider checks are approved, configure the
separate one-shot reminder job for the proposed 08:00 `Asia/Ho_Chi_Minh` time.
Verify the provider and an authorized test inbox before enabling real delivery.
[Scheduler, ledger and ambiguous delivery handling](https://github.com/TrueLatone/budget-companion/blob/810ba4e262319a7917be1737d47e9729da60a3f2/docs/testing/results/build-4/integration-acceptance/kan-94-scheduler.md)
