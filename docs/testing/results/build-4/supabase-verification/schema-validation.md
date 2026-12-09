# Schema validation

The harness compares the migrated application tables to Alembic and SQLAlchemy
metadata. The comparison covers column types, nullability, server defaults,
foreign keys, and index and uniqueness changes. It also inspects primary keys,
named check constraints, FK deletion actions and PostgreSQL index definitions.
PG-14 exercises representative unique, foreign-key and check violations using
savepoints. The ledger's composite key is `(task_id, reminder_date)`, with a
cascading task foreign key. The canonical application inventory includes the
14 model tables and Alembic's revision table. Supabase-managed schemas are
outside the application comparison. The schema and constraint acceptance
evidence came from the disposable server. The live Supabase catalog returned
zero application tables and zero unexpected tables in `public`. The harness
checks Supabase Auth records separately and leaves Supabase-managed schemas
outside the application table comparison. The default-grant check blocked
creation of the 14 application tables, so their live structure and constraints
could not be validated. [Disposable schema inventory](automated/local-postgres/schema-inventory.json) · [Live starting catalog](automated/supabase-session/preflight-access-review/report.json) · [Per-case outcomes](test-results.csv)
