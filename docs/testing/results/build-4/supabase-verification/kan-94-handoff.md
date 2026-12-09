# KAN-94 database and delivery handoff

The disposable migration evidence supports the single head `19a01e000005` and
the reminder ledger. The Supabase-specific gate is open until an authorized test
endpoint can be reached and its migration and workflow checks pass.

For deployment, isolate the production database from testing. Store
`DATABASE_URL` and `FLASK_SECRET_KEY` in the deployment secret store, configure
hostname-verified TLS and set `SESSION_COOKIE_SECURE=true` for HTTPS. Use a
reviewed migration role and run `python -m flask --app app db upgrade` once per
release before starting web instances. Read `db current` and check `/api/health`
and `/api/health/database` afterward. Review the hosted connection limit across
all web workers and the reminder job. Keep `pool_pre_ping` and size the
SQLAlchemy pool and overflow for the approved runtime and connector mode.

After the deployment and external-provider checks are approved, configure the
separate one-shot reminder job for the proposed 08:00 `Asia/Ho_Chi_Minh` time.
Verify the provider and an authorized test inbox before enabling real delivery.
[Scheduler, ledger and ambiguous delivery handling](../integration-acceptance/kan-94-scheduler.md)
