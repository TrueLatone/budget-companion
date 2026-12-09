# KAN-94 database and delivery handoff

The disposable migration evidence supports the single head `19a01e000005` and
the reminder ledger. The authorized Supabase Session pooler passed connection
and Flask health checks. Live migrations and workflow checks remain open until
the test project's default API table grants are corrected.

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
[Scheduler, ledger and ambiguous delivery handling](../integration-acceptance/kan-94-scheduler.md)
