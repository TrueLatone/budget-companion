# KAN-105 — Scenario Obligation Mapping (UC13–UC21)

- **Target:** PA5 Section c.2 requires **at least 5 automated system/UI scenarios per use case** (for UC13–UC21 = 45 scenarios; vs. 9 existing scenarios in `PA04-BudgetCompanion-Cypress/cypress/e2e/` = 36 gap / 31 obligations for UC14–UC21).
- **Important:** The repository does not contain an original enumerated list of the "31 scenario obligations" referenced in team chat; this table maps all **49 authored Cypress scenarios** against UC13–UC21 and their actual execution results from `automated/cypress-run-kan105.log` (`32 PASS / 17 FAIL`).

| Use Case | Count | Mapped Cypress Scenarios | Latest Live Run Status |
| --- | :---: | --- | --- |
| **UC13** View Expense Plan (Day/Month/Year) | **5** | `expense-plan-views.cy.js` (3: Day, Month, Year); `uc13-uc14-views-and-dues.cy.js` (`UC13-04` header switcher, `UC13-05` EN/VI toggle) | 4 PASS, 1 FAIL (`UC13-04` header link obscured) |
| **UC14** View Task Due Dates & Payment Status | **5** | `expense-workflows.cy.js` (`UC14` toggle paid/unpaid); `uc13-uc14-views-and-dues.cy.js` (`UC14-02`..`UC14-05`) | 5 PASS, 0 FAIL |
| **UC15** Check In Planned Expense | **5** | `uc15-uc16-checkin-and-record.cy.js` (`UC15-01`..`UC15-05`) | 4 PASS, 1 FAIL (`UC15-04` future check-in count selector) |
| **UC16** Record Expense for Planned Task | **7** | `expense-workflows.cy.js` (below plan, above plan); `uc15-uc16-checkin-and-record.cy.js` (`UC16-03`..`UC16-07`) | 1 PASS, 6 FAIL (multiple modals in DOM; needs `.modal.show` scoping) |
| **UC17** Confirm No Expense | **6** | `expense-workflows.cy.js` (`UC17` no_expense); `uc17-uc18-no-expense-and-unexpected.cy.js` (`UC17-02`..`UC17-06`) | 3 PASS, 3 FAIL (`Tasks assigned in range` requires KAN-98 `b10a781`; modal selector) |
| **UC18** Record Unexpected Expense | **6** | `expense-workflows.cy.js` (`UC18` with scope); `uc17-uc18-no-expense-and-unexpected.cy.js` (`UC18-02`..`UC18-06`) | 4 PASS, 2 FAIL (collapsed `<details>` row visibility assertion) |
| **UC19** View Expense History | **5** | `expense-workflows.cy.js` (`UC19` date filter); `uc19-history-search-kan98.cy.js` (`UC19-02`..`UC19-05`) | 3 PASS, 2 FAIL (row count after shared DB state; KAN-98 heading on `main`) |
| **UC20** Edit Expense Record | **5** | `uc20-uc21-edit-and-delete.cy.js` (`UC20-01`..`UC20-05`) | 3 PASS, 2 FAIL (missing `PLANNED` row after filter; Bootstrap modal close timing) |
| **UC21** Delete Expense Record | **5** | `uc20-uc21-edit-and-delete.cy.js` (`UC21-01`..`UC21-05`) | 5 PASS, 0 FAIL |
| **TOTAL** | **49** | **7 spec files** in `PA04-BudgetCompanion-Cypress/cypress/e2e/` | **32 PASS, 17 FAIL** |
