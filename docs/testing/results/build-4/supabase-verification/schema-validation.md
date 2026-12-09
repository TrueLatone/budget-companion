# Schema validation

The harness compares the migrated application tables to Alembic and SQLAlchemy
metadata. The comparison covers column types, nullability, server defaults,
foreign keys, and index and uniqueness changes. It also inspects primary keys,
named check constraints, FK deletion actions and PostgreSQL index definitions.
PG-14 exercises representative unique, foreign-key and check violations using
savepoints. The ledger's composite key is `(task_id, reminder_date)`, with a
cascading task foreign key. The canonical application inventory includes the
14 model tables and Alembic's revision table. Supabase-managed schemas are
outside the application comparison. The live starting catalog returned zero
application tables and zero unexpected tables in `public`. After remediation
and migration, the live PostgreSQL 17.12 comparison passed for all 14 model
tables. `postgres` owns all application tables and the revision table. The
effective-access audit denied all eight table privileges to both application-facing
API roles across all 15 tables. The report identifies managed schemas separately.
[Disposable schema inventory](automated/local-postgres/schema-inventory.json) · [Live schema inventory](automated/supabase-live/results/schema-inventory.json) · [Effective privileges](automated/supabase-live/post-migration-access.json) · [Per-case outcomes](test-results.csv)
