# KAN-93 default privilege audit and remediation

The test project owner confirmed that **Enable Data API** and **Automatically
expose new tables** were both disabled at project creation. The earlier gate
measured database ACLs. It correctly detected SQL grants and could not infer
the Dashboard toggle state. Supabase distinguishes the creator's default
privileges from the separate defaults used by `supabase_admin`. Turning off
automatic exposure can also leave SQL-only grants. [Supabase default privilege guide](https://supabase.com/docs/guides/api/securing-your-api#default-privileges) · [Managed creator defaults](https://supabase.com/kb/troubleshooting/cant-change-the-default-privileges-of-supabase_admin-in-the-public-schema-448af9)

## Database findings

The SQLAlchemy connection used by Flask-Migrate authenticated through the
Session pooler with verified TLS. PostgreSQL reported both `session_user` and
`current_user` as `postgres`, with `public` as the active schema. The verified
test database had zero application tables, no Alembic revision and no Auth users.

| Creator and grantor | Schema and object type | Grantees reviewed | Observed privileges |
| --- | --- | --- | --- |
| `postgres` | `public` tables | `anon`, `authenticated` | `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE`, `REFERENCES`, `TRIGGER`, `MAINTAIN` on future tables. These defaults apply to migration-created application tables. |
| `supabase_admin` | `public` tables | `anon`, `authenticated`, `postgres`, `service_role` | The same eight privileges for objects created by the managed role. |
| `postgres` | `public` tables | `postgres`, `service_role` | The same eight privileges for the owner and privileged service role. |

The [full catalog snapshot](automated/supabase-live/default-acl-before.json)
records every creator, affected schema, object type, grantor, grantee,
privilege and grant option. The security finding was the direct CRUD and
other table grants under **creator `postgres`**. The `supabase_admin` rows
belong to a different creator. With the Data API disabled as reported by the
owner, the issue was unnecessary SQL permissions on future application tables.

## Authorized test-project remediation

Applied this statement in a transaction, scoped to future `public` tables
created by `postgres` and the two application-facing API roles.

```sql
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
REVOKE SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER, MAINTAIN
ON TABLES FROM anon, authenticated;
```

The before and after catalogs differed by exactly 16 grants. All other ACL
entries matched, including `supabase_admin`, `service_role`, global defaults,
sequences, functions and managed schemas. The `public` usage grants also
matched. A fresh verified connection confirmed that `anon` and `authenticated`
had zero effective defaults for application tables before running Alembic.
[Remediation transcript](automated/supabase-live/acl-remediation.log) · [After snapshot](automated/supabase-live/default-acl-after.json) · [Passed pre-migration preflight](automated/supabase-live/pre-migration-preflight.json)

## Readback after migration

The catalog confirmed `postgres` as owner of all 14 application tables and
`alembic_version`. Each of the eight checked privileges was denied to both
roles on every table, for 240 effective-permission denials. The remediated
default ACLs, managed schema inventory and schema usage still matched the
post-remediation snapshot. [Readback log](automated/supabase-live/post-migration-access.log) · [Table-by-table results](automated/supabase-live/post-migration-access.json)
