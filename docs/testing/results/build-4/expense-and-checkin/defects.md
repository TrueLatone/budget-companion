# Defect report (Build 4)

No open defects remain in Build 4 for `expense-and-checkin`.

## Retest and resolution of Build 3 defects

| Defect ID | Title | Function | Severity | Status | Resolution |
| --- | --- | --- | --- | --- | --- |
| **B005** | Missing view mode switcher (Day / Month / Year) on Expense Planning header | UC13 | Medium | **Closed** | Fixed in KAN-84 (`83b06ce`). Added Day / Month / Year navigation buttons in `app/templates/pages/expenses.html`. Retested `TC-UC13-UI02` on 2026-12-04: **PASS**. |
| **B001** | Food guidance meal breakdown (30%/40%/30%) missing on UI | UC12 | Low | Closed | Verified accordion in Day view (Build 3). |
| **B002** | Missing UI action to toggle PaymentStatus between PAID/UNPAID | UC14 | Medium | Closed | Resolved in KAN-72 / PR #17 (Build 3). |
| **B003** | Missing Budget Impact Scope input field on Unexpected Expense form | UC18 | Low | Closed | Resolved in KAN-72 / PR #17 (Build 3). |
| **B004** | Expense History displays transactions in oldest-first order | UC19 | Low | Closed | Resolved in KAN-72 / PR #17 (Build 3). |
