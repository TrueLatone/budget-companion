# KAN-92 defects and retests

| ID | Initial finding | Resolution and retest |
| --- | --- | --- |
| KAN92-TEST-01 | WTForms rejected `.test` login and profile fixtures before they could exercise the authenticated flow. | Used reserved `example.com` fixture addresses for UI flows, with mocked or loopback-only transport. ER-01–ER-03 and ER-17 exercise the corrected fixtures. |
| KAN92-TEST-02 | Migration verification compared SQLite's reflected UUID text with ORM-decoded UUID objects. The integration invariant also expected every primary-key column to be a UUID. | Compared preservation with the same reflected representation. The schema test now verifies the ledger's calendar-date primary-key component and retains UUID checks for entity identifiers. |
| KAN92-TEST-03 | Unscoped pytest discovery picked up third-party test files from an existing Cypress dependency cache under `instance/`. | Ran the entire repository suite explicitly from `tests/`, which contains every tracked pytest case. The dependency cache and prior evidence were preserved. |
| KAN92-ENV-01 | The workspace virtual environment referenced a removed interpreter. The disposable PostgreSQL distribution also lacked `createdb`. | Installed Python and test dependencies in a temporary environment. Created the empty test databases with psycopg in the same loopback cluster and stopped it after both migration checks passed. |
| KAN92-TEST-04 | The legacy browser smoke test still looked for the old label shared by Dashboard reminders before email was added. | Updated the smoke test to select the explicit Dashboard label in both languages and use the repository's Alembic head. See the [initial run](automated/browser-dashboard-reminders-initial.log) and [retest](automated/browser-dashboard-reminders.log). |

Delivery failure retests cover a definite SMTP rejection followed by a safe
retry, a lost SMTP acknowledgment and a database failure after SMTP acceptance.
An overlapping worker is checked while the first worker holds a claim. See the
[focused test log](automated/pytest-focused.log) and
[full regression log](automated/pytest-full.log) for the actual outcomes.
