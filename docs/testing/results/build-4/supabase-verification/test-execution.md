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
