# KAN-97 integration review · 11 December 2026

This round continued the reviewed integration at `b46eed4a1a1d2031dedcf41fd4eb21c6be917a66` against main `0eb2c2c10ba3fe9e53360d712829f75f82d2c949`. PR #33's original commits are `e057079` and `649d7d9d78d3e44f0dd0b1bdd266d95c8c503b2a`. Merge `b3ffe5288d7db0aa458dd162d35462799e6ecec4` preserves the verified GitHub head as its second parent. PR #31's original head `094fdd2d8c1b022044cf73f68eaea950d2541107` remains an ancestor through merge `995790c`. The database isolation fixes and tested source are in `78a197638e6023774fb071ffa18fee7887961737`. [PR #33](https://github.com/TrueLatone/budget-companion/pull/33) · [PR #31](https://github.com/TrueLatone/budget-companion/pull/31)

The review covered the Expense Category model, all four changed test files, and the seven changed evidence files. The member report retains its own PostgreSQL 18.6 results of 169 Expense and Dashboard tests, 48 metadata constraints, 48 migrated constraints, and five migration tests. It also records 263 SQLite passes and seven skips. The original instructions and logs describe that run's configuration. [Member report and original logs](../expense-and-checkin/kan-97-postgres-verification.md)

## Database safety and defects

| Entry point | Review and integration fix |
| --- | --- |
| Ordinary pytest and app import | Restored the KAN-93 environment isolation before importing the application. Ordinary fixtures use in-memory SQLite or a pytest temporary file and the guard verifies the opened SQLite file where it manages the fixture. The local application configuration does not supply test connection parameters. |
| General PostgreSQL fixture and KAN-97 concurrency | The PR's database-name substring check and `ALLOW_NON_TEST_DATABASE` bypass could admit a shared target. Runtime PostgreSQL requires an explicit `TEST_DATABASE_URL`. The URL must provide a numeric loopback address, an explicit port, a PostgreSQL user and a dedicated test database name. URL query parameters are rejected. The connection checks the actual server and client addresses, port, database, role, exact effective search path and generated schema identity. Concurrent service workers use those same guarded checkouts. |
| Schema-constraint fixture | The PR's metadata `drop_all` and migrated `TRUNCATE ... CASCADE` could target unrelated tables. Each parameter gets a fresh schema. The metadata setup uses `create_all` and the migrated setup runs Alembic, on their guarded connections. This also avoids mixing Alembic revision state with metadata resets. |
| Migration fixture | The PR accepted a separate URL without validating it, including for downgrade. `TEST_MIGRATION_DATABASE_URL` receives the same validation and must name a separate database from `TEST_DATABASE_URL`. Online upgrade and downgrade run inside their own disposable schema, with a temporary SQLite file used in ordinary pytest. PostgreSQL offline SQL generation opens no connection. |
| Setup, cleanup and parallelism | PostgreSQL cleanup drops only the generated schema after rechecking the connection, schema owner and OID. A new schema per fixture keeps overlapping workers and concurrent runs apart. The path contains just the fixture schema for ORM, Alembic and worker sessions. The previous bulk table resets and override mechanism were removed. |
| Test servers and other test helpers | Recommendation Cypress disables dotenv before importing the app and verifies the exact randomized SQLite file on every checkout, including both startup and scenario resets. Budget-browser, KAN-87 and reminder capture use explicit disposable SQLite, as do the direct SQLite helpers inside pytest. The preserved local shared Cypress launcher disables dotenv, clears the inherited app DSN and provisions its own per-run SQLite file. The separate KAN-93 workflows used a freshly provisioned loopback database for their existing CLI, catalog and two-process checks. `run-local.cmd` is the development launcher and uses its local development SQLite database. |

The 23 added safety regressions cover remote Supabase and pooler URLs, misleading database names, missing port and query overrides, database/role/port/address/search-path mismatches, replaced schema identity and mismatched temporary SQLite. An attempted pytest collection with a synthetic Supabase URL and the old bypass set exited at configuration with code 4 and printed only the variable and target requirements.

### Running the guarded suites

Ordinary SQLite uses `python -m pytest -q tests` with both test URL variables unset. To use PostgreSQL, provision a disposable server listening directly on loopback and set `TEST_DATABASE_URL` to a database named `budget_companion_test` or `budget_companion_test_<suffix>`. Provide the user, numeric address and port in the URL. To exercise the migration tests and migrated schema constraints on PostgreSQL, also set `TEST_MIGRATION_DATABASE_URL` to a separately named disposable database. The fixture creates, verifies and cleans up its own schema in each database. Use `TEST_SCHEMA_MODE=migrated` to use Alembic in the general `app` fixture or `create` for ORM metadata.

## SQLite and ID retention

The collected IDs from `b46eed4` exactly matched the union of the 769 KAN-93 IDs and the 42 IDs from the prior review. The new collection contains 841 distinct IDs. All 811 baseline IDs are present. Of the 30 additions, 23 safety cases passed in the ordinary run and seven PostgreSQL-only cases were skipped. The full ordinary run finished with **834 passed, zero failures or errors, seven skips**. [Node ID comparison](automated/kan97-test-id-comparison.json) · [Added IDs](automated/kan97-added-test-ids.txt)

## PostgreSQL retests

Both servers were freshly provisioned and bound to numeric loopback. The fixture-backed tests used distinct runtime and migration databases. The selected files also retain their existing pure-Python, offline SQL and explicitly SQLite-specific cases. Counts within a row overlap the 496-node selected set unless indicated.

| Verification | PostgreSQL 17.12 | PostgreSQL 18.6 |
| --- | ---: | ---: |
| Selected pytest sessions with migrated runtime fixtures | 496 passed | 496 passed (219 + 277) |
| Failed, errored or skipped in those sessions | 0 | 0 |
| Expense, concurrency and Dashboard files from the member command | 169 passed | 169 passed |
| PostgreSQL-only concurrency on migrated schema (included above) | 7 passed | 7 passed |
| PostgreSQL-only concurrency on ORM metadata (separate repeat) | 7 passed | 7 passed |
| Constraint nodes with ORM metadata and migrated schema | 48 + 48 passed | 48 + 48 passed |
| Migration module, including offline SQL and graph checks | 5 passed | 5 passed |
| Recommendation and reminder files | 185 + 41 passed | 185 + 41 passed |
| Preserved KAN-93 cross-module workflows (separate harness) | 15 passed | 15 passed |

Duplicate check-in, Actual versus No Expense, transaction rollback, concurrent edit/delete, CHECK constraints, Expense history, Dashboard totals and Budget-to-Expense schedule handoff passed. Recommendation tests ran with the integrated rules. The reminder exercises used mocked delivery. A separate isolation probe on both servers ran two overlapping fixtures in one database, observed distinct generated schemas, verified their cleanup and preserved a synthetic same-named table in `public`. [Counts from JUnit](automated/kan97-verification-counts.json) ? [17.12 workflows](automated/kan97-postgresql-17.12-workflows.txt) ? [18.6 workflows](automated/kan97-postgresql-18.6-workflows.txt)

## Schema and application behavior

The Expense Category expression compiles to `lower(trim(category_name))` on SQLite and PostgreSQL's canonical `lower(TRIM(BOTH FROM category_name))` on PostgreSQL. The migrated and metadata constraints cover case- and whitespace-normalized uniqueness in both built-in and owner-specific namespaces. Tests also cover separation across owners and between built-in and owned categories. SQLite's Alembic inspector skips expression-based index reflection. Its behavior tests verify uniqueness and the migration tests verify both index names in the catalog. PostgreSQL reflects and compares the expressions directly.

Fresh disposable databases on SQLite, PostgreSQL 17.12 and PostgreSQL 18.6 each passed `flask db heads`, `flask db upgrade`, `flask db current` and `flask db check` at the single head `19a01e000005`. The migration directory is byte-identical to the main baseline.

## Browser retest and repository hygiene

The unchanged Recommendation spec passed **36 of 36** on locked Cypress 16.5.0 in Edge 158. The first sandboxed launch failed during Cypress module loading. The next launch timed out on fixture requests. The successful retest ran the same fixture in a diagnostic launcher, confirmed it could seed a scenario over HTTP before starting Edge, and kept the test server in the launcher's own process. No browser assertion, fixture code or dependency was changed for the retry. The successful run hit 398/591 Recommendation Python lines and 170/214 branches. [Browser and coverage result](automated/kan97-recommendation-cypress.json)

The repository hygiene review covered the candidate history and the final patch. It checked for credential patterns and unexpected environment files, database files, keys and archives. The only matching remote DSNs were deliberate placeholders in the guard regression. `git diff --check` passed. The original checkout retains its local Cypress files and uncommitted `.gitignore` work.

## Remaining work and deployment

- KAN-99 has no new matching GitHub branch or submission PR and Jira shows zero attachments, comments and Web links. Shared navigation, Dashboard comparison, unallocated-funds behavior, localization and responsive acceptance remain in scope. [KAN-99](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-99)
- KAN-100 has the preserved local shared Cypress draft. The issue has zero Jira attachments, comments and Web links, and there is no new matching GitHub branch or submission PR. The prior draft passed 12 of 15 as written. The three Expense language assertions passed after changing their expected labels in a separate disposable copy. Shared runner, selectors, test-fixture and reporting consolidation remain for KAN-100 and KAN-102. [KAN-100](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-100) · [Original draft run](automated/shared-cypress-results.json) · [Disposable locale retest](automated/shared-cypress-locale-retest.json)
- KAN-102's Recommendation Cypress suite, role instructions and coverage tools remain in the original PR #31 history. Project-wide Python and applicable JavaScript coverage, a shared browser runner and consolidated reporting remain in PA5 scope. [KAN-102](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-102)
- The integrated code and local migration checks are inputs to KAN-94. Deployment readiness still depends on the KAN-99 release-scope decision and verification in the approved deployment environment, including TLS and least-privilege configuration, migration and core smoke tests. Reminder scheduler and external delivery verification belong to the separately authorized deployment. [KAN-94](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-94) · [Deployment handoff](../supabase-verification/kan-94-handoff.md)
