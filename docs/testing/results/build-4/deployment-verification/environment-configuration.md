# Environment configuration

## Local development

The existing `run-local.cmd`, `python -m flask --app app` and SQLite defaults are the ordinary development entry points. Development uses local HTTP and the usual locally configured cookie policy. Tests retain the disposable SQLite and explicit loopback PostgreSQL rules from PR #34. [.env.example](../../../../../.env.example)

## Hosted WSGI and administrative commands

Set secrets in the provider's secret store or the approved operator process environment. Use the same stable Flask key across the approved staging web processes and restarts.

| Variable | Value |
| --- | --- |
| FLASK_SECRET_KEY | At least 32 characters from a secure generator. The Render manifest generates a placeholder-free value. |
| DATABASE_URL | Application URI for an authenticated psycopg PostgreSQL connection. Include user, password, host, port and database from the approved project. Percent-encode credentials. Use direct or Session pooler; omit the query string. The web and scheduled job use the runtime role. Use the migration role only in the reviewed one-off operator session. |
| DATABASE_SSL_ROOT_CERT | Readable file containing the provider CA. For Render use /etc/secrets/postgres-ca.crt. |
| APP_TRUSTED_HOSTS | Exact lowercase hostnames separated by commas. Render's injected RENDER_EXTERNAL_HOSTNAME supplies the default. Railway configuration includes the generated hostname and healthcheck.railway.app. |
| FLASK_SKIP_DOTENV / FLASK_DEBUG | Use 1 / 0 for Flask CLI invocations. The wsgi:app factory bypasses dotenv and forces debug off. |
| PORT | Provided by the host. Gunicorn binds 0.0.0.0 to this port or 8000 for a Linux rehearsal behind an HTTPS ingress. |
| PAYMENT_REMINDERS_* | Job-only delivery configuration described in [Scheduler verification](scheduler-verification.md). |

The production entry point always sets Secure, HttpOnly and SameSite=Lax on the session cookie. It assumes the configured HTTPS ingress terminates TLS, uses the original allowed Host, and keeps forwarded host, scheme and client address outside the trust chain. Run it behind the approved ingress. Configure HTTPS redirects at that ingress. The application pool has two slots, zero overflow, a five-second queue timeout, a five-second driver connect timeout, checkout pre-ping and 900-second recycling. Credentials and bound SQL parameters are excluded from request diagnostics. [Gunicorn settings](https://gunicorn.org/reference/settings/) · [Supabase SSL verification](https://supabase.com/docs/guides/platform/ssl-enforcement)
