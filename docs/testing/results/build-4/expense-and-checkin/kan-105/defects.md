# KAN-105 — Defect List (`expense-and-checkin`, Build 4)

No open defects remain in `expense-and-checkin` after KAN-98 (`b10a781`).

| Defect ID | Title | Function / UC | Severity | Status | Resolution & Evidence |
| --- | --- | --- | --- | --- | --- |
| **B001** | Food guidance meal breakdown (30%/40%/30%) missing on UI | UC12 | Low | Closed | Verified collapsible accordion in Day view (Build 3). |
| **B002** | Missing UI action to toggle PaymentStatus between PAID/UNPAID | UC14 | Medium | Closed | Resolved in KAN-72 / PR #17 (Build 3). |
| **B003** | Missing Budget Impact Scope input field on Unexpected Expense form | UC18 | Low | Closed | Resolved in KAN-72 / PR #17 (Build 3). |
| **B004** | Expense History displays transactions in oldest-first order | UC19 | Low | Closed | Resolved in KAN-72 / PR #17 (Build 3); locked by `test_history_records_are_newest_first`. |
| **B005** | Missing view mode switcher (Day / Month / Year) on Expense Planning header | UC13 | Medium | Closed | Fixed in KAN-84 (`83b06ce`); verified via `test_expenses_header_includes_day_month_year_view_switcher`. |
| **KAN98-D01** | History mixed range-scoped summary/transactions with task-total actuals without clear labels | UC19 | Medium | Closed | Fixed in KAN-98 (`b10a781`). Added `Actual in range`, `Actual (task total)`, and bilingual caption in `expense_history.html`. Verified via `test_history_separates_range_actual_from_all_task_actual`. |
| **KAN98-D02** | `docs/architecture/api-contracts.md` listed History ordering as ascending instead of newest-first | UC19 | Low | Closed | Fixed in KAN-98 (`b10a781`). Updated API contract to `expense_date DESC, id DESC`. |
