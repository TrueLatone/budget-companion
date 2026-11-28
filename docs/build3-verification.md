# Build 3 integration verification

## PA4 candidate on 28 November 2026

The local PA4 integration starts at main `440b3f7` and includes KAN-73 Dashboard and the testing contributions from PRs #21–#23. After those merges, the tracked suite passed **633 tests**, with zero failures or skips and 288 warnings on Linux, Python 3.14.6, pytest 9.2.0 and disposable SQLite. The sole Alembic head is `19a01e000003`.

Chrome for Testing 158 verified both core workflows and the Dashboard gate. The Dashboard retest covered owned-month selection, category details, three- and six-month navigation, comparison and progress, Day-mode persistence, and the matching Expense modal. B002 toggles, all B003 impact scopes, B004 newest-first History, and UC12's original Day/Week/Month amounts stayed available. The approved primary workflow is UC10 includes UC11, with confirmation and schedule writes in one transaction.

B005 remains open. Expense navigation lacks a complete Day/Month/Year switcher. English month arrows retain Vietnamese accessibility labels, Vietnamese schedule labels can still show Rent, and History ranges can span several owned periods. Same-period completeness and the shorter-month interpretation need requirements clarification. UC28 and UC29 are deferred, and UC04, UC07 and UC31 are planned. The release review uses local SQLite and offline PostgreSQL SQL verification. Live PostgreSQL acceptance remains a deployment check. [Current API contracts](architecture/api-contracts.md) · [Component scope](pa4-test-coverage-matrix.md)

## Historical run on 26 November 2026

On 26 November 2026 the team verified runtime source `bdb4825` using disposable SQLite databases and offline PostgreSQL migration SQL. The integration candidate subsequently landed in `main` at `d61475d` through [PR #15](https://github.com/TrueLatone/budget-companion/pull/15).

## Verified behavior

| Check | Result |
| --- | --- |
| Full pytest suite on `bdb4825` | 564 passed, 0 failures, errors or skips, and 284 warnings |
| Budget planning and scheduling | Confirmation validates the saved plan and creates its schedule in one transaction. A failed schedule rolls back confirmation, and a retry preserves tasks and check-ins. |
| Migration and legacy funds | Tests upgraded previously populated SQLite databases and verified that funding, plan allocations, task limits and expense records were preserved. |
| Expense check-in and Dashboard | Tests verified repeat-safe recording, confirmed zero, History persistence and Dashboard totals. Unrecorded check-ins remain unknown. |
| Recommendations | Tests covered early guidance and data-ready recommendations. Accepting a supported recommendation updates its status and preserves confirmed allocations, task limits and savings. |
| Browser checks | All 16 Chrome HTTP and layout checks passed across four routes, two languages and desktop/mobile viewport sizes. The run used synthetic data in a disposable local database. |

The [API contracts](architecture/api-contracts.md) describe the implemented scheduling and data-completeness rules. The [v1.2 baseline review](requirements/baseline-review.md) records the difference between the verified automatic scheduling behavior and the explicit UC10/UC11 handoff. The [pytest guide](../tests/README.md) provides regression commands.

The browser run used viewport emulation. Physical devices, additional browsers, and live PostgreSQL migration and concurrency remained outside that run. The payment-status and budget-impact-scope controls, History ordering, and some translated strings remained open UI issues. The automated and browser summaries cover the recorded runs. The official PA4 case designs, raw evidence and consolidated execution report are maintained separately in restricted project storage. See the [public component testing scope](pa4-test-coverage-matrix.md).
