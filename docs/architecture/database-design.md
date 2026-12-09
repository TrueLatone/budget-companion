# Shared database design — KAN-19

KAN-19 established the 13 shared entities. Build 4 adds a delivery ledger for
scheduled payment reminders.
Models live in `app/models/` and are exported through `app.models` for
Flask-Migrate. See [the entity dictionary](entity-dictionary.md) for all attributes.

## Build 4 email reminder migration

The single Alembic head `19a01e000005` follows `19a01e000004`. It adds the
default-off email opt-in and nullable locale to `user_preferences`. The new
`payment_reminder_deliveries` table uses `(task_id, reminder_date)` as its
primary key and references `assigned_expense_tasks` with `ON DELETE CASCADE`.
The command reads financial tables and writes its delivery states in the ledger.
Fresh migration and upgrade from `19a01e000004` ran on SQLite and disposable
PostgreSQL, including preservation of existing account and financial data.
[Migration evidence](../testing/results/build-4/integration-acceptance/migration-verification.md)

## Supabase connection and isolation

Flask uses psycopg 3 and SQLAlchemy over PostgreSQL. Flask sessions, CSRF and
service-level ownership authorize application requests. The KAN-93 harness
checks the authorized test target separately from ordinary pytest. For server
processes and migrations use a verified TLS direct connection, or the Session
pooler when the network only supports IPv4. Review DB grants and Data API
exposure before inserting fixtures. Use a migration role for schema ownership
and a minimally privileged runtime role for deployment.
[KAN-93 security and environment review](../testing/results/build-4/supabase-verification/security-verification.md)

## Build 3 planning-unit migration — 26 November 2026

Verified head is `19a01e000003`, following `19a01e000002` on the single Alembic
chain. `budget_months.planning_unit` is a required integer with Python/server
default `1000`. Upgrade sets existing rows to `1` to preserve one-VND legacy
distributions. The KAN-70 integration fix removes the feature migration's funding
recalculation: no saved `available_vnd`, confirmed allocation, savings, task,
purchase, ID or audit timestamp is inferred or rewritten. Disposable upgrade
tests cover funding below/equal/above the original confirmed total, modified
current limits and non-thousand legacy amounts. New-month defaults and repeated
upgrades are checked. Live PostgreSQL remains untested; offline SQL compilation
is not staging execution.

This migration is still an integration candidate. A database already migrated
with the original feature revision may already have had its funds changed;
re-running upgrade at the same revision cannot undo that. An owner must compare
its backup/audit evidence and approve any correction separately. Do not infer
the original funds from allocations or run a blanket restoration on live data.

New Budget plans and original schedule limits respect the month unit; purchases
and later current limits can retain individual VND precision. Units are enforced
by services, not a database enum/check constraint. Funds lock after any plan is
generated. Confirmation and initial scheduling share one transaction under the
approved [Build 3 contract](api-contracts.md). An explicit authorized deletion
workflow now exists at `POST /budget-periods/<month_id>/delete`; it requires the
matching month confirmation and deletes that month's financial children in
dependency order. This is distinct from the database's FK restrictions.

## Tracking interval and existing data

Tracking start is required and has the same calendar year/month as month_start.
Legacy NULL values backfill to month_start, preserving prior full-month semantics.
Creation time does not establish historical tracking start. Explicit tracking dates
supplied during expansion are preserved. Backfill leaves IDs, funds, created_at
and updated_at unchanged and generates no tasks or financial transactions.

Period creation accepts an optional date; omission defaults to the first day,
including direct ORM inserts. The existing UI accepts it on creation and shows
it in the list. Funds editing leaves it unchanged. Changing it after financial
activity requires a separate reviewed workflow.

## Database guarantees

- One preference per user and one review per month at most.
- One CONFIRMED plan per month at most (partial unique index); multiple GENERATED
  alternatives may coexist.
- One allocation per (plan, planned expense), one task per (allocation, assigned
  date), and one detail per (adjustment, task).
- At most one adjustment per non-NULL recommendation; multiple manual adjustments
  may have NULL recommendation references.
- Nonnegative funds, savings, estimates, task limits and adjustment limits;
  positive allocations, transactions and optional minimums; valid due days/ratings.
- Allowed plan types, stored statuses, priorities, record types and frequencies.
- PLANNED requires task/category; UNEXPECTED requires category/priority and no
  task; FUNDS_ADDED has no task/category/priority. Scope follows the rule above.
- FKs and lookup indexes for relations, transaction dates and payment due dates.

Preference/category owner FKs use CASCADE. The existing users-to-budget-months
cascade remains unchanged. New financial FKs use RESTRICT to prevent silent
loss of referenced history. Direct deletion of a user/month with financial children
is blocked; the explicit Build 3 owned-month workflow above removes children first.
ORM parent relationships defer restrictions to the database even when loaded.

## Rules that require services

Models do not implement financial workflows or authorize arbitrary writes.
Services must derive ownership from the existing authenticated session and check
every referenced month/category/plan/task and JSON task ID. Simple FKs do not
prove common ownership or that a plan and planned expense share a month.

Services must enforce P0 requirements, P1 minimums, funding feasibility,
confirmed-plan immutability and original-funds conservation/snapshots. Mutable
available_vnd is not historical truth. Weekly boundaries, partial periods,
pre-tracking bills, cross-month late payments and automatic versus accepted
adjustments remain feature decisions; no scheduling/reallocation policy is
silently selected by the models.

Check-in services must sum all task transactions, reject NO_EXPENSE while spending
exists, and recalculate outcomes on edits/deletions. Completeness excludes
pre-tracking dates and never treats missing data as zero. Reports exclude
FUNDS_ADDED from spending. Funds additions must atomically insert the record and
update funds once using a token and replay-payload validation. Uniqueness alone
does not implement idempotent financial behavior.

Adjustments must be accepted if recommendation-driven, contain at least one
detail, touch eligible future tasks in one authorized month, protect minimums,
preserve original limits and atomically update current limits plus history.
KAN-21 now implements budget setup, candidate allocations and confirmation using
these existing tables, without a migration. Confirmation locks the budget month
row on PostgreSQL, checks ownership, P0/P1 requirements and exact conservation,
and relies on the existing partial unique index for the single confirmed plan.
Confirmed allocations, savings and expense setup are not edited by Budget
services. Their sum preserves the original plan funding total even if mutable
available_vnd later changes. No separate funds snapshot column is introduced.
KAN-23 now consumes confirmed allocations through the KAN-21 service and creates
UUID-linked tasks atomically and repeatably. Daily, clipped calendar-week and
monthly periods share the entire allocation using integer remainder splitting.
The full confirmed allocation covers the tracking interval; original limits sum
to its monthly allocation without changing Budget's saved amounts or funds.
Retries preserve task UUIDs, original/current limits, recorded transactions and
check-in/payment states, and reject incompatible saved schedules. Bills due
before tracking retain their original due date and start UNPAID rather than
being silently considered paid or discarded.

Spending uses positive integer transactions and month-scoped retry tokens with
payload comparison. Multiple planned transactions per task are summed; an
explicit NO_EXPENSE check-in creates no zero-amount record and conflicts while
spending exists. Deleting the last purchase restores PENDING, not NO_EXPENSE.
Unknown check-ins/missing schedule periods keep comparison totals NULL.
The original KAN-27 integration did not change the schema. It derives
read-only analysis from these confirmed tasks and actual transactions, persisting
only Recommendation and optional MonthlyReview metadata. Financial ACCEPT adjustments are disabled;
BudgetAdjustment/Detail are not activated. Dashboard integration, funds additions
and adjustment activation remain separate workflows. See the
[KAN-27 contract](components/kan27-spending-analysis.md).
See the [KAN-21](components/kan21-budget-planning.md) and [KAN-23](components/kan23-expense-planning.md)
contracts.

## Append-only migration history

```text
de12e989405f  existing foundation (unchanged)
    -> 19a01e000001  add nullable tracking_start_date
    -> 19a01e000002  backfill/enforce tracking; create 11 missing tables
    -> 19a01e000003  preserve legacy planning unit 1; new-period default 1000
```

For rolling deployment: expand, deploy writers supplying the tracking date, then
finalize. Old writers must not remain active after NOT NULL is enforced. SQLite
parent-table batch alteration occurs before adding incoming financial FKs.

## Security

Existing Flask session authentication, password hashing, CSRF and ownership checks
remain in place. Credentials stay server-side. Supabase Data API exposure and
RLS require separate review: using a server-side SQLAlchemy connection does not
implicitly provide per-user database authorization.
