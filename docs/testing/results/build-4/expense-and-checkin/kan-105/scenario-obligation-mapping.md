# KAN-105 — Scenario Obligation Mapping (UC13–UC21)

- **Target:** PA5 Section c.2 requires **at least 5 automated system/UI scenarios per use case** (for UC13–UC21 = 45 scenarios; vs. 9 existing scenarios in `PA04-BudgetCompanion-Cypress/cypress/e2e/` = 36 gap / 31 obligations for UC14–UC21).
- **Important:** The repository does not contain an original enumerated list of the "31 scenario obligations" referenced in team chat; therefore the number 31 is recorded as **unverified**. This table maps all **49 authored Cypress scenarios** against UC13–UC21 and their actual execution results from `automated/cypress-run-kan105-49of49.log` (**49 PASS, 0 FAIL**, executed on disposable worktree `wt-kan98` @ `b10a781`).

| Use Case | Count | Mapped Cypress Scenarios | Latest Live Run Status (`49of49`) |
| --- | :---: | --- | --- |
| **UC13** View Expense Plan (Day/Month/Year) | **5** | `expense-plan-views.cy.js` (3: Day, Month, Year); `uc13-uc14-views-and-dues.cy.js` (`UC13-04` header switcher, `UC13-05` EN/VI toggle) | **5/5 PASS** |
| **UC14** View Task Due Dates & Payment Status | **5** | `expense-workflows.cy.js` (`UC14` toggle paid/unpaid); `uc13-uc14-views-and-dues.cy.js` (`UC14-02`..`UC14-05`) | **5/5 PASS** |
| **UC15** Check In Planned Expense | **5** | `uc15-uc16-checkin-and-record.cy.js` (`UC15-01`..`UC15-05`) | **5/5 PASS** |
| **UC16** Record Expense for Planned Task | **7** | `expense-workflows.cy.js` (below plan, above plan); `uc15-uc16-checkin-and-record.cy.js` (`UC16-03`..`UC16-07`) | **7/7 PASS** |
| **UC17** Confirm No Expense | **6** | `expense-workflows.cy.js` (`UC17` no_expense); `uc17-uc18-no-expense-and-unexpected.cy.js` (`UC17-02`..`UC17-06`) | **6/6 PASS** |
| **UC18** Record Unexpected Expense | **6** | `expense-workflows.cy.js` (`UC18` with scope); `uc17-uc18-no-expense-and-unexpected.cy.js` (`UC18-02`..`UC18-06`) | **6/6 PASS** |
| **UC19** View Expense History | **5** | `expense-workflows.cy.js` (`UC19` date filter); `uc19-history-search-kan98.cy.js` (`UC19-02`..`UC19-05`) | **5/5 PASS** *(`UC19-02` verified on `b10a781` worktree)* |
| **UC20** Edit Expense Record | **5** | `uc20-uc21-edit-and-delete.cy.js` (`UC20-01`..`UC20-05`) | **5/5 PASS** *(fixed `UC20-05` modal transition wait)* |
| **UC21** Delete Expense Record | **5** | `uc20-uc21-edit-and-delete.cy.js` (`UC21-01`..`UC21-05`) | **5/5 PASS** |
| **TOTAL** | **49** | **7 spec files** in `PA04-BudgetCompanion-Cypress/cypress/e2e/` | **49 PASS, 0 FAIL** |
