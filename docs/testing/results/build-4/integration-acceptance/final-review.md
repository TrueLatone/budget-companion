# KAN-92 final pre-merge review

The local review branch is `feature/KAN-92-build4-integration`, targeting
`main` at `6b283d2ecd0c0a5ba233df13bd76eb8471c94841`. Application and regression
source was verified at `1c90743eb56e2449a5e10eb279f8226075b6ae50`. The final commit
adds documentation and evidence to that source.

## Regression provenance

The baseline and candidate were separately extracted with `git archive` into
disposable directories. The baseline collected **738** unique pytest node IDs.
The candidate collected **769**, retaining every baseline ID and adding 31.
The isolated final run passed all 769. Each JUnit case was matched to the
candidate inventory by class and parametrized test name.

[Baseline IDs](automated/final-review/baseline-test-ids.txt) ·
[Candidate IDs](automated/final-review/candidate-test-ids.txt) ·
[Run provenance](automated/final-review/provenance.json) ·
[Final console log](automated/final-review/pytest-final.log) ·
[Final JUnit](automated/final-review/pytest-final.xml)

## Delivery, migration and evidence review

| Review area | Finding |
| --- | --- |
| Ownership and preferences | Email candidates come from confirmed schedules joined to the owner. The authenticated preference form uses CSRF and session ownership. The command rechecks the user's active status, email opt-in, bill eligibility and Vietnam date before contacting SMTP. |
| Recipient and financial state | The command reads `users.email` for the recipient immediately before composing the digest. ER-17 and the pre-send address-change test verify updated addresses. ER-16 compares all database tables and verifies the delivery ledger is the only table the job changes. |
| Overlapping runs and partial failure | The unique task/date key and conditional upsert protect against competing workers. Confirmed rejection can retry. An unknown SMTP outcome or a database failure after acceptance can suppress that day's message to avoid duplicates. SMTP can still finish a message already in flight when an account setting changes. |
| Schema preservation | `19a01e000005` is the sole head and follows `19a01e000004`. Fresh and previous-schema upgrades passed on SQLite and disposable PostgreSQL, preserving existing account, preference and financial rows. |
| Evidence and local work | Published evidence uses synthetic fixtures and loopback services. Logs omit local profile paths and host names. The change set includes `.env.example` with empty SMTP credential fields. The actual `.env`, databases and pre-existing Cypress work are outside the commit history. |

The [acceptance matrix](acceptance-matrix.md) records all 31 use cases and
separately ties the team's decisions to verification. The
[evidence index](README.md) links the actual migration logs, screenshots and
loopback SMTP messages. [Operator failure handling](kan-94-scheduler.md)

## Remaining release work

- **KAN-93** Configure and test Supabase PostgreSQL on a separate test database. Verify migrations, schema constraints, persistence and application configuration there. [KAN-93](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-93)
- **KAN-94** Deploy the release candidate and verify its configured environment, authentication and core workflows. Activate the scheduled job and verify external provider acceptance and delivery to an authorized test inbox. [KAN-94](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-94) · [Scheduler handoff](kan-94-scheduler.md)
