# KAN-93 test execution

The normal suite ran on 9 December 2026, Vietnam time, from an isolated Git
snapshot with the test-only database guard active. All 769 KAN-92 node IDs were
collected and passed. The application, migration and test files remain
byte-equivalent to the regression source. Disposable PostgreSQL separately
passed all 15 cases and the previous Build 4 upgrade. [SQLite log](automated/sqlite-regression.log) · [JUnit](automated/sqlite-regression.xml) · [IDs](automated/sqlite-test-ids.txt) · [Regression source and environment](automated/run-metadata.json) · [Local PostgreSQL report](automated/local-postgres/report.json)

The first Supabase probe could not reach the IPv6 Direct endpoint. The Session
pooler restored connectivity with verified client TLS, but the creator's
default SQL grants stopped the migration before any application writes. Those
historical executions remain in the evidence. The authorized remediation
removed exactly 16 grants. A fresh read-only check confirmed the same empty
test database and zero effective default table privileges for both API roles.
[Direct probe](automated/supabase/report.json) · [Original ACL blocker](automated/supabase-session/preflight-access-review/report.json) · [Remediation and readback](default-privilege-remediation.md)

The live harness reached `19a01e000005`, verified an unchanged schema on the
repeat upgrade, and passed PG-01 through PG-12. Browser capture timed out during
PG-13, so this execution recorded PG-13 as failed and PG-14 and PG-15 as not
run. A subsequent run used the same committed synthetic fixture. It ran the
restart without the optional browser capture and passed PG-13, PG-14 and PG-15.
The retest then captured all three authenticated screens in Chromium.
See the live metadata for source and environment provenance and the CSV for
the separate observations from each execution. [Initial live results](automated/supabase-live/results/report.json) · [Initial JUnit](automated/supabase-live/results/junit.xml) · [Targeted retest](automated/supabase-live/retest/report.json) · [Retest JUnit](automated/supabase-live/retest/junit.xml) · [Live metadata](automated/supabase-live/run-metadata.json) · [All test observations](test-results.csv)
