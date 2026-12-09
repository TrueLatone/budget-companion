# KAN-93 test execution

Run date is 9 December 2026 in Vietnam. The normal suite ran from an isolated
Git snapshot of the merged application and migrations with the test-only
environment guard applied. It collected all 769 node IDs from the KAN-92
manifest and passed every test. The fixture code forces disposable configuration
even when invoked from a clone containing `.env`. [SQLite log](automated/sqlite-regression.log) · [JUnit](automated/sqlite-regression.xml) · [IDs](automated/sqlite-test-ids.txt)

The local PostgreSQL harness runs against an empty loopback database and keeps
run-specific synthetic data in that disposable cluster. The historical migration
check uses separate empty databases. The remote harness first requests verified
TLS and reads only catalog metadata and record-presence flags after connection.
On this run the Supabase endpoint could not be reached and remote workflow
checks did not execute. [Per-environment results](test-results.csv)

Application source and migration source are unchanged from the merged baseline.
The execution record identifies the verification-tool commit, tree and runtime.
[Execution metadata](automated/run-metadata.json)

## Session pooler retest

The new dotenv URL was checked in a fresh Flask process. IPv4 DNS and TCP
passed. Certificate verification succeeded with the provider CA after the
system trust store rejected the chain. The live read-only catalog and both
HTTP health endpoints confirmed the PostgreSQL 17.12 test database. PG-01
passed, PG-02 is blocked on default table grants, and PG-03–PG-15 were not run.
Application and migration sources remain byte-equivalent to the source used
for the 769-test regression. The harness-only changes were retested separately
on disposable PostgreSQL. [Live health JUnit](automated/supabase-session/health-junit.xml) · [Live access check](automated/supabase-session/preflight-access-review/report.json) · [Disposable harness retest](automated/session-harness-local-retest/results/junit.xml)
