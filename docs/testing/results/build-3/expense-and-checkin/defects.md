# Defect report

| Defect detail | Value |
| --- | --- |
| Title | Missing view mode switcher (Day / Month / Year) on Expense Planning header |
| Defect ID or public issue link | B005 (Internal KAN-64 Defect) |
| Component | expense-and-checkin |
| Affected Test Case IDs and Use Case IDs | TC-UC13-UI02 (UC13) |
| Build version and commit SHA | Build 3 (commit 440b3f7) |
| Environment | Windows 11 / Chrome 131.0 & Edge 131.0 |
| Severity or priority | Medium / Normal |

## Preconditions and test data

1. An authenticated user exists with an owned active BudgetMonth and a confirmed budget plan.
2. The user has accessed the Expense Planning page (`/expenses`).

## Reproduction steps

1. Log in to the application and navigate to the Expense Planning page (`/expenses`).
2. Observe the page header and navigation controls.
3. Notice that only "Today" (`Hôm nay`) and "History" (`Lịch sử`) buttons are rendered in the header navigation.
4. Attempt to locate or click controls to switch between "Day", "Month", and "Year" views as specified in Use-case Specs 2.13 (UC13 step 2).

## Expected result

The header or page navigation should provide accessible controls/tabs allowing the student to switch directly between Day view (`view=day`), Month view (`view=month`), and Year view (`view=year`).

## Actual result

No view switcher buttons or tabs are rendered in `app/templates/pages/expenses.html`. The page is constrained to the Day view layout (calendar grid on the left, daily tasks on the right). Users can only access Month or Year views by manually editing the browser URL query parameter (`?view=month` or `?view=year`).

## Evidence links

- Affected template: `app/templates/pages/expenses.html:143-145`
- Affected test case: `TC-UC13-UI02` in [test-results.csv](test-results.csv)

## Retest and resolution

- **Status:** Open (Pending UI team fix for Build 4 or maintenance release).
- **Recommended fix:** Add a segmented button group or tab strip in `app/templates/pages/expenses.html` header containing links for Day, Month, and Year view modes with active state styling.

---

# Historical Resolved Defects (Build 3)

| Defect ID | Title | Function | Severity | Resolution Status |
| --- | --- | --- | --- | --- |
| **B001** | Food guidance meal breakdown (30%/40%/30%) missing on UI | UC12 | Low | Closed (Verified accordion in Day view) |
| **B002** | Missing UI action to toggle PaymentStatus between PAID/UNPAID | UC14 | Medium | Corrected in the PR #17 integration merge `e5b09c6` and merged to main through PR #20 |
| **B003** | Missing Budget Impact Scope input field on Unexpected Expense form | UC18 | Low | Closed (Resolved in KAN-72 / PR #17) |
| **B004** | Expense History displays transactions in oldest-first order | UC19 | Low | Closed (Resolved in KAN-72 / PR #17) |
