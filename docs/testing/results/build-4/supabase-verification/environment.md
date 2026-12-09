# KAN-93 environment

The merged baseline is `810ba4e262319a7917be1737d47e9729da60a3f2`, tree
`c547ba6ead0bb4ae1f320f64e8fc5653d15e3d2b`. Work is on
`feature/KAN-93-supabase-verification`. The test runtime is Python 3.12.12,
pytest 9.2.0 and psycopg 3.3.9, with libpq 18.4. See the
[execution metadata](automated/run-metadata.json) for source identity.

The local `.env` is ignored and untracked. The harness loaded its existing
`DATABASE_URL`, normalized it to `postgresql+psycopg`, and recognized the direct
Supabase endpoint format and port 5432. A synthetic URL round trip decoded
reserved password characters. The configured endpoint returned an AAAA record
and no A record. Windows resolution returned `11004`; a direct IPv6 TCP probe
returned `10051` (no network route). The harness requested `verify-full`, but
the connection could not reach TLS or authenticate. Supabase server version,
database identity and existing schema remain unverified. The loopback runs used
disposable PostgreSQL 17.12 independently of Supabase.
[Supabase probe](automated/supabase.log) · [Sanitized network observations](automated/supabase-network.log) · [Supabase connection modes](https://supabase.com/docs/guides/database/connecting-to-postgres)
