# KAN-93 environment

The merged baseline is `810ba4e262319a7917be1737d47e9729da60a3f2`, tree
`c547ba6ead0bb4ae1f320f64e8fc5653d15e3d2b`. Work is on
`feature/KAN-93-supabase-verification`. The test runtime is Python 3.12.12,
pytest 9.2.0 and psycopg 3.3.9, with libpq 18.4. See the
[execution metadata](automated/run-metadata.json) for source identity.

## Initial Direct attempt

The local `.env` is ignored and untracked. The harness loaded its initial
`DATABASE_URL`, normalized it to `postgresql+psycopg`, and recognized the direct
Supabase endpoint format and port 5432. A synthetic URL round trip decoded
reserved password characters. The configured endpoint returned an AAAA record
and no A record. Windows resolution returned `11004`; a direct IPv6 TCP probe
returned `10051` (no network route). The harness requested `verify-full`, but
the connection could not reach TLS or authenticate. Supabase server version,
database identity and existing schema could not be verified in that attempt.
The loopback runs used disposable PostgreSQL 17.12 independently of Supabase.
[Supabase probe](automated/supabase.log) · [Sanitized network observations](automated/supabase-network.log) · [Supabase connection modes](https://supabase.com/docs/guides/database/connecting-to-postgres)

## Session pooler retest

A fresh Flask process loaded the updated dotenv URL with psycopg 3. The
Session pooler hostname matched Supabase's expected format, and the target
fingerprint matched the same authorized project and database. DNS returned
three IPv4 addresses, and TCP port 5432 was reachable. The system trust store
could not validate the certificate. The retry using Supabase's published CA
and `sslmode=verify-full` verified the client-to-pooler certificate and hostname
and authenticated to PostgreSQL **17.12**. [Fresh config check](automated/supabase-session/fresh-app-config-retest.log) · [IPv4 probe](automated/supabase-session/network.log) · [Supabase CA documentation](https://supabase.com/docs/guides/integrations/build-a-supabase-oauth-integration/database-token-access-for-trusted-partners#step-4-connect)

Both Flask health endpoints returned HTTP 200, and SQLAlchemy pre-ping
replaced a closed pooled connection. `pg_stat_ssl` reported `false` on the
separate pooler-to-database connection. The access check found zero application
tables, zero Alembic revisions and no Supabase Auth users. [Health and pool recovery](automated/supabase-session/health-report.json) · [Read-only catalog check](automated/supabase-session/preflight-access-review/report.json) · [Supabase on pooler TLS](https://supabase.com/kb/troubleshooting/pg_stat_ssl-shows-ssl-false-when-connecting-via-the-connection-pooler-59edc3)

## Live migration and acceptance run

The same authorized test project passed preflight after remediation. Its
Session pooler, PostgreSQL 17.12 version and certificate verification matched
the read-only retest. The migration engine used `postgres` in `public`, and
the post-migration catalog confirmed that owner on all application tables.
The separate pooler-to-database TLS observation remained `false`.
[ACL audit and scope](default-privilege-remediation.md) · [Live execution metadata](automated/supabase-live/run-metadata.json)
