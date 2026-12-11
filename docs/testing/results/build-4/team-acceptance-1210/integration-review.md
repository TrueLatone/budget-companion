# Integration review

## KAN-95 Budget Planning

The Jira log identifies `810ba4e262319a7917be1737d47e9729da60a3f2` on clean `main`. The diff through KAN-93 contains no changes to the app, migrations or the focused test bodies. The KAN-93 pytest fixture change explicitly forces disposable SQLite for the standard run. The PostgreSQL retest supplies an isolated PostgreSQL fixture to the same 72 test nodes.

| Area | Evidence |
| --- | --- |
| P0, P1, P2 and exact VND | BP-11, BP-12, BP-13, BP-15 through BP-17, BP-21 and BP-26 verify fixed P0 obligations, P1 floors, flexible allocations, plan totals and integer schedule splits. |
| UC28 prior-month reuse | Previous confirmed plan, owned empty destination, full and recurring-only copy, input validation and rejection of unauthorized or invalid reuse. Browser check BP-49 covers recurring-only. |
| UC29 savings target | Blank target, exact maximum, excess rejection, hints in both locales and all strategy outputs. Browser checks BP-56 and BP-57 cover the maximum edge. |
| Confirmation and schedule | BP-20 through BP-27 and BP-39 cover persistence, one confirmed plan, rejection before confirmation, 34 generated tasks, idempotence and exact schedule amounts. KAN-93 PG-15 separately injects a schedule failure and verifies rollback. |
| PostgreSQL | Nhan reported 72 passes and nine browser checks against migrated PostgreSQL 16.2. The retest uses PostgreSQL 17.12. |

## KAN-101 Recommendation

The change affects one explanation code in the zero-change proposal branch. A P1 increase constrained by zero available savings reports `NO_AVAILABLE_SAVINGS`. A P1 reduction stopped at the floor reports `P1_MINIMUM`. The recommended amount and actual financial state are unaffected by the explanation change.

| Area | Evidence reviewed |
| --- | --- |
| UC23 and UC24 | Existing service and API tests plus exact 80% and 110% boundary nodes, P0 protection, P1 floor, savings-limited increases and Cypress REC-S01 through REC-S08, REC-S17 through REC-S21 and REC-S33 through REC-S34. |
| UC25 and F18 | At least 10 complete purchases, three categories, 30 days and 80% completeness, with confirmed plan and applicable schedule/check-in evidence. Malformed records count toward the rate. February remains subject to the 30-day readiness criterion. |
| UC26 | Current and future months remain provisional, valid feedback persists, and invalid rating, comment and cutoff inputs preserve the previous response. Explicit No Expense supports a complete zero-spend review when the period is otherwise complete. |
| Ownership and read-only behavior | Existing ownership and financial-snapshot tests cover page, detail, generation, decision and feedback paths. Cypress checks state after each scenario and establishes a new fixture snapshot after its deliberate stale-source mutation. ACCEPT, dismissal and feedback update Recommendation or Review metadata. |

## Integration and Cypress handoff

The merge preserved Khiêm's original commit as a parent. Git resolved the three-way merge without file conflicts. A separate maintainer commit made the optional coverage import lazy to keep the standard pytest environment working. KAN-95 is verification-only. KAN-97 and KAN-99 were limited to discovery.

| Concern | Local shared draft | PR #31 Recommendation harness |
| --- | --- | --- |
| Package and browser | Root Cypress 15.21.2, shared runner defaults to Chrome | Cypress 16.5.0, module runner uses Electron |
| Selectors | Shared login helpers and English sign-in, plus localized core feature assertions | Direct login selectors, Vietnamese page text, form action and API assertions |
| Fixture and startup | Node launches Python, Alembic migrates a per-run SQLite file, `cy.task` seeds and inspects | Python launches a loopback server on an ephemeral port with per-case SQLite resets, token-protected fixture routes and a controlled clock |
| Outputs | `instance/cypress-runs/run-*/` with JUnit, JSON, logs, videos and failure screenshots | Coverage output `system/` with JUnit, JSON, logs, coverage reports and failure screenshots |
| Coverage | Browser/JUnit evidence | Server-side line and branch coverage, plus AST-derived function-entry hits for Recommendation. Shared JavaScript is outside this measurement. |
| Scenarios | 15 original core cases across login, Budget Period, Budget Planning, Expense and Dashboard | 36 UC23–UC26 cases with explicit Recommendation ownership |

For the PA5 review of KAN-100 and KAN-102, compare browser support on both pinned versions, then choose one workspace lockfile and a runner that can start either fixture mode. Keep scenario IDs, controlled-clock and invalid-data fixtures, real CSRF, ownership checks and financial snapshots. Share stable login and navigation selectors while retaining explicit localization assertions. Use per-run database, port and report directories with layer and component names. Instrument application JavaScript where owned and preserve separate Python unit and browser-driven coverage contexts. Require a scenario ID and count comparison before retiring either configuration.

## Before KAN-94 deployment

Review the evidence and approve an integration PR from the local branch. Attach or link the independent Jira evidence and obtain decisions on the pending KAN-97 and KAN-99 scope for the release candidate. After release authorization, configure the approved deployment database with verified TLS, secrets and least-privilege grants. Run the migration once and check Alembic `19a01e000005`, deployed health, authentication and core smoke workflows. Confirm scheduler configuration and explicit authorization for the external inbox check before activating the reminder job. [KAN-94](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-94) · [Database and deployment handoff](../supabase-verification/kan-94-handoff.md) · [Reminder scheduler](../integration-acceptance/kan-94-scheduler.md)

After approval, push the integration branch and open one PR against `main` with the original PR #31 commit, the coverage compatibility fix and the evidence commit. Cross-link PR #31 so the team can record where Khiêm's commit landed. Track shared testing infrastructure in its own follow-up after KAN-100 and KAN-102 review.
