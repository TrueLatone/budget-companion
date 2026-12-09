# Schema validation

The harness compares the migrated application tables to Alembic and SQLAlchemy
metadata. The comparison covers column types, nullability, server defaults,
foreign keys, and index and uniqueness changes. It also inspects primary keys,
named check constraints, FK deletion actions and PostgreSQL index definitions.
PG-14 exercises representative unique, foreign-key and check violations using
savepoints. The ledger's composite key is `(task_id, reminder_date)`, with a
cascading task foreign key. The canonical application inventory includes the
14 model tables and Alembic's revision table. Supabase-managed schemas are
outside the application comparison. PostgreSQL evidence in this package came
from the disposable server. [Schema inventory](automated/local-postgres/schema-inventory.json) · [Per-case outcomes](test-results.csv)
