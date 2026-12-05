# KAN-87 requirements acceptance

The test basis was the submitted Vision and Use-Case Specification v1.2,
the PA4 case workbook, the Build 3 Account and Dashboard records, and the
Build 4 Budget Planning, Expense and KAN-82 records. The expected results
from existing designs were retained in the case register. The new supporting
checks document the behavior exercised in this run.

## Payment reminders

UC31 specifies an in-app view of upcoming unpaid scheduled bills, due-date
and paid exclusions, an informative empty state and owned data. It describes
opening the selected owned budget month and leaves the reminder window for
agreement. These results verify the current implementation under provisional
policy. Formal acceptance remains open for these decisions.

- Selected-month filtering when a single date window spans adjacent months.
- Today through today plus three calendar days, inclusive, using Vietnam dates.
- Including both recurring and one-off scheduled bills.
- Excluding overdue unpaid bills.

The browser and regression fixtures also observed that a legacy dated task
without a stored payment status displays as unpaid. The Account setting
defaults to enabled when there is no preference row. Saving the setting changes
reminder visibility. The application derives the list at read time. These
checks cover the current feature behavior.

## Dashboard and preferences

The Dashboard readiness, totals and warning checks exercise the current rules.
Team acceptance of the unallocated-funds presentation, comparison of shorter
prior months, tracking completeness and provisional deltas is still open.
The earlier Dashboard REQ-01 remains open. The KAN-82 decision on F32 keeps
budget alerts as a stored preference pending an approved alert workflow.
UC04 saves the preferred plan. Plan preselection has no approved requirement.

## Execution constraints

Testing used synthetic accounts and disposable SQLite. The initial
loopback-only browser could not load Bootstrap. The targeted retest used
verified local copies of the pinned assets and passed native History dialog
activation and submission. Browser checks of History filtering and the
earlier edit and delete submissions remain in the original execution record.
Cloud deployment and live PostgreSQL acceptance remain outside this execution.
