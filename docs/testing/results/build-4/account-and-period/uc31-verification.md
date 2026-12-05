# KAN-82 payment reminders

The 5 December 2026 local integration uses the submitted v1.2 use-case specification, Vision F32, F33, F36 and F38, the PA4 Dashboard UI design and the five existing UC31 functional cases. It starts from Build 4 commit `6e6528690acd6e9b238596b8f5b1988aa9de8690`. The Dashboard design provides the existing card layout, and the UC31 cases establish the displayed fields, empty state, due-date and paid exclusions, and ownership checks.

[Use-case and feature mapping](../../../../requirements/use-case-index.md) · [Functional cases](../../build-3/account-and-period/test-cases.csv) · [KAN-75](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-75) · [KAN-69](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-69) · [KAN-81](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-81)

## Reminder behavior

When enabled, the Dashboard derives the list from the authenticated user's existing confirmed schedule for the selected budget month. It lists unpaid tasks by due date and shows the expense name, due date, payment status and the current task limit labeled as the planned amount. The amount is the planned spending limit. Each expense links to the existing payment-status controls in Expense Planning for its due date. Marking a task paid removes its reminder on the next Dashboard load. Dashboard reads leave accounts, preferences, budgets, schedules, check-ins and expense records unchanged.

The implementation uses today through today plus three calendar days, inclusive, in Vietnam time. It computes this window on each Dashboard load. Due dates from an adjacent month are visible when that owned month is selected, including around New Year's Day. It excludes overdue items, paid items and items without due dates. Recurring and one-off bills both qualify when scheduled with a due date. A legacy dated task with no payment status follows Expense Planning's unpaid display convention.

The submitted UC31 specification leaves the reminder window open, and the reviewed local material does not record a later decision on recurring-only eligibility, overdue reminders or timing. The date window, recurrence rule and overdue exclusion are provisional. Reminder delivery is in-app only. Dashboard comparison and completeness rules are outside this verification.

## Preference enforcement

| Preference | Behavior |
| --- | --- |
| `payment_reminders_enabled` | Controls the Dashboard reminder panel. Accounts without a preference row default to enabled. |
| `preferred_plan_type` | Saved by UC04. The submitted specification requires persistence and validation. Plan preselection has no supporting requirement and is deferred. |
| `budget_alerts_enabled` | Saved by UC07. F32 describes near-limit and exceeded-limit alerts. The current build exposes task status and financial information, with no standalone alert delivery flow. Enforcement is deferred until an alert workflow is approved. |

## Test coverage

| Case | Verification |
| --- | --- |
| TC-UC31-01 | Due-today, upcoming, planned amount, order, link and read-only snapshot. |
| TC-UC31-02 | Empty state when no unpaid payments are in the window. |
| TC-UC31-03 | Missing, earlier and later due dates excluded. |
| TC-UC31-04 | Existing Expense Planning status action removes the reminder. A database snapshot verifies that only the intended payment status changes. |
| TC-UC31-05 | Foreign month and payment requests return 404. The Dashboard requires authentication. |
| Additional regression | Saved preference toggle, default with no row, EN/VI dates and amounts, Vietnam midnight, leap-month and year boundaries, recurring and one-off bills, and legacy unset payment status. |

Automated cases are in `tests/test_dashboard_payment_reminders.py`. The local Chrome check runs `python tools/check_payment_reminders.py <evidence-directory>` from the worktree with Playwright installed. It migrates a temporary SQLite database and uses two synthetic sign-ins. It permits browser requests to the loopback server, so the layout check uses local styles and fallback fonts. The browser log and screenshots, pytest logs and XML, test collections, and source identity are retained with the local verification backup. The migration head remains `19a01e000004`.
