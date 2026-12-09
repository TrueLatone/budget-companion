# KAN-92 migration verification

| Path | Observed result |
| --- | --- |
| SQLite 3.50.4, empty database | Applied the full chain through `19a01e000005`. The application schema matched Alembic metadata, and authenticated HTTP startup succeeded. |
| SQLite 3.50.4, previous Build 4 at `19a01e000004` | Upgraded a synthetic user with an existing plan preference, two disabled legacy choices and a confirmed expense schedule. Account and task rows persisted, the new email value defaulted to false, and email locale remained unset. |
| SQLite historical round trip | The existing downgrade and re-upgrade test passed while preserving account and Budget Period rows. |
| PostgreSQL dialect, offline | The full migration chain compiled, including the opt-in default and composite claim key. |
| PostgreSQL 17.12, new loopback database | Applied the full chain, verified the single revision and table set, and exercised opt-in, claim persistence and repeat suppression with mocked transport. |
| PostgreSQL 17.12, previous Build 4 loopback database | Seeded the earlier schema and upgraded it. The original preference values and existing account and financial table rows persisted. The email preference defaulted to false, and a second run on the same day produced no repeat. |

The ledger has a cascading foreign key to `assigned_expense_tasks` and a
composite primary key of `(task_id, reminder_date)`. The only Alembic head is
`19a01e000005`. [SQLite and offline checks](automated/pytest-focused.xml) · [Disposable PostgreSQL console](automated/postgres-verification.log)
