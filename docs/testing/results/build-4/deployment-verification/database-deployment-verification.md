# Database deployment verification

## Verified locally

The production factory and admin CLI used fresh PostgreSQL 17.12 with TLS and SAN-verified loopback connections. A preflight verified the actual database, role, port, server version, SSL and empty catalog before migration. Flask-Migrate reported one head and reached 19a01e000005. The following check reported zero upgrade operations. The catalog contained 14 application tables, 27 indexes and 33 CHECK constraints. Both canonical category expression indexes and the one-confirmed-plan index were present. [Sanitized local catalog and migration log](automated/database.txt)

The migration and application roles were distinct. The application role could perform DML on the 14 application tables and lacked schema CREATE and access to alembic_version. Local readback showed zero configured default ACL entries for the migration role and zero effective application grants to PUBLIC, anon and authenticated. When a disposable pooled connection was terminated, pre-ping established a new backend and SQL succeeded. Supabase-managed roles, certificates, pool capacity and the deployed database remain pending.

## Approved staging database setup

1. Use a deployment-specific Supabase project. Compare its project reference with the approved staging ticket or owner record and compare the endpoint directly against the dashboard Connect panel. Record an owner-confirmed target identifier separately from any URI or password. If using the Session pooler, confirm the project-qualified role name and port 5432. Prefer direct where IPv6 or an approved IPv4 option is actually available. [Supabase connection modes](https://supabase.com/docs/guides/database/connecting-to-postgres)
2. Download the project CA. Review Database → Settings → SSL Configuration and coordinate SSL enforcement with the authorized project owner before starting connections. Use sslmode=verify-full and the supplied CA on the client. For pooler connections, also verify SSL enforcement on the second leg and record pg_stat_ssl after connection. The historical KAN-93 project had client verification with a plaintext backend leg before enforcement; that observation does not establish the staging configuration. [Supabase SSL enforcement](https://supabase.com/docs/guides/platform/ssl-enforcement) · [Pooler backend TLS](https://supabase.com/kb/troubleshooting/pg_stat_ssl-shows-ssl-false-when-connecting-via-the-connection-pooler-59edc3)
3. Prepare a migration owner or authorized migration role with schema and object DDL rights, and a separate login for runtime DML. Store DSNs separately. From the operator machine, set PGHOST, PGPORT, PGDATABASE, PGUSER, PGSSLROOTCERT and PGSSLMODE=verify-full in the secure process environment. Supply authentication through the approved prompt or password file. Run `psql -X -v ON_ERROR_STOP=1` and `\conninfo`. Compare current_database(), current_user, inet_server_port(), current_schema() and SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid() against the approved target. For a pooler compare the backend identity and the connection endpoint separately. Keep the passwords and full connection strings out of transcripts.
4. Use the read-only SQL below before writes. Review the shape of public, creator-specific default privileges, inherited/explicit grants, and Database → Data API exposed schemas. Use a project with no unintended application table exposure. Verify effective privileges for PUBLIC, anon, authenticated, service_role, authenticator and every runtime role present. Preserve managed schemas; any permission change requires a target-specific review.
5. Apply the [common migration commands](deployment-plan.md#common-build-migration-and-start) with the approved migration role. Review the schema and exact grants after the one-time upgrade. Confirm the runtime role has schema USAGE and only the SELECT/INSERT/UPDATE/DELETE permissions it needs on the explicit application tables. Grant sequence access only when needed. Keep runtime DDL, managed schemas and Alembic revision writes outside those permissions. Recheck privileges for new tables on each deployment. Run staging smoke only after these checks.
6. Record dashboard-observed database and pool limits, active backends and headroom for migration, monitoring and the deferred reminder job. The initial web pool limits each instance to two connections. Allow four across old and new instances when the host overlaps releases.

~~~sql
SELECT current_database(), current_user, current_schema(), inet_server_port();
SELECT ssl, version FROM pg_stat_ssl WHERE pid = pg_backend_pid();

SELECT n.nspname, pg_get_userbyid(d.defaclrole) AS creator, d.defaclobjtype, d.defaclacl
FROM pg_default_acl d LEFT JOIN pg_namespace n ON n.oid = d.defaclnamespace
WHERE n.nspname = 'public' OR d.defaclnamespace = 0;

SELECT t.tablename, r.rolname, p.privilege
FROM pg_tables t
CROSS JOIN pg_roles r
CROSS JOIN (VALUES ('SELECT'), ('INSERT'), ('UPDATE'), ('DELETE'), ('TRUNCATE'), ('REFERENCES'), ('TRIGGER')) p(privilege)
WHERE t.schemaname = 'public'
  AND r.rolname IN ('anon', 'authenticated', 'service_role', 'authenticator')
  AND has_table_privilege(r.rolname, format('public.%I', t.tablename), p.privilege)
ORDER BY t.tablename, r.rolname, p.privilege;

SELECT tablename, indexname, indexdef FROM pg_indexes WHERE schemaname = 'public'
ORDER BY tablename, indexname;
~~~

Also inspect the PUBLIC and actual runtime roles using has_table_privilege and has_schema_privilege; PUBLIC is a grant pseudo-role and is omitted from pg_roles. Review effective privileges and published APIs together. [Prior test-project ACL evidence](../supabase-verification/automated/supabase-live/post-migration-access.json)

### Runtime grant allowlist

After the project owner approves the role and the catalog matches the candidate, use the migration owner to apply only the DML grants below. In psql set runtime_role to the already approved login with \set runtime_role your_verified_role. If staging inspection finds conflicting inherited or creator-default grants, record them and review the necessary project-specific changes with the owner before modifying them. The runtime role stays outside the migration-owner group.

~~~sql
GRANT USAGE ON SCHEMA public TO :"runtime_role";
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
  public.assigned_expense_tasks, public.budget_adjustment_details, public.budget_adjustments,
  public.budget_allocations, public.budget_expenses, public.budget_months, public.budget_plans,
  public.expense_categories, public.expense_records, public.monthly_reviews,
  public.payment_reminder_deliveries, public.recommendations, public.user_preferences, public.users
TO :"runtime_role";

SELECT has_schema_privilege(:'runtime_role', 'public', 'USAGE') AS schema_usage,
       has_schema_privilege(:'runtime_role', 'public', 'CREATE') AS schema_create,
       has_table_privilege(:'runtime_role', 'public.alembic_version', 'UPDATE') AS revision_write;
~~~

The expected result is true, false, false. Verify the current hosted catalog again after each migration. Use the migration role for flask db current and db check.

### Sequence grant readback

The candidate uses UUIDs and produced no owned sequences. If the staging inspection finds sequences, identify their owners and privileges before granting any. This query reports effective privileges for PUBLIC, each listed API role that exists, and the verified runtime role. Review listed sequences against the actual application catalog.

~~~sql
WITH principals(principal) AS (
    SELECT 'public'::name
    UNION ALL
    SELECT rolname FROM pg_roles
    WHERE rolname IN ('anon', 'authenticated', 'service_role', 'authenticator', 'bc_runtime')
)
SELECT c.relname AS sequence_name, pg_get_userbyid(c.relowner) AS sequence_owner, principal, privilege
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
CROSS JOIN principals
CROSS JOIN (VALUES ('USAGE'), ('SELECT'), ('UPDATE')) permissions(privilege)
WHERE c.relkind = 'S' AND n.nspname = 'public'
  AND has_sequence_privilege(principal, c.oid, privilege)
ORDER BY 1, 3, 4;
~~~
