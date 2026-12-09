# Database security verification

Budget Companion connects server-side through SQLAlchemy and psycopg 3. Flask
authentication, owned queries and CSRF protect its HTTP flows. The app uses
neither Supabase Auth nor public database APIs. The harness verifies the host
format and test target fingerprint, requires hostname-verified TLS for a live
connection, uses a read-only preflight, and rejects existing application records
or Auth users before writing. It checks PostgreSQL default grants and effective
application-table privileges for `anon` and `authenticated`. No policies or API
exposure settings were changed. [Supabase security guidance](https://supabase.com/docs/guides/api/securing-your-api)

The remote project settings require manual confirmation. For a submission
screenshot, show only the following settings and crop the project identity,
connection strings, API keys, certificates and personal data:

1. **Connect** panel with the connection method and port visible.
2. **Integrations → Data API** showing the Enable Data API setting and, if enabled, any exposed schemas and automatic table exposure.
3. **Database → Settings** showing SSL enforcement status. Keep the CA certificate as a local configuration file for TLS checks.

Separate the DDL migration role and least-privileged application login for
deployment. Keep passwords, URLs and Flask keys in the local ignored `.env` or
deployment secret store. Grant application access only to the runtime role and
use a separate authorized test project. [Supabase SSL settings](https://supabase.com/docs/guides/platform/ssl-enforcement)
