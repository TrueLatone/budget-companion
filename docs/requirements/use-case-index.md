# Use-case index and Feature–UC mapping

The Use-Case Specification v1.2 (27 November 2026) includes all 31 use cases in its textual index and embedded model. The feature labels below come from the model. Build 3 status refers to the implementation and evidence on the [reviewed source baseline](../build3-verification.md). A passing regression covers its exercised behavior and does not certify the whole case.

| UC | Use case | Model features | Build 3 status | Source and coverage |
| --- | --- | --- | --- | --- |
| UC01 | Register an account | F35 | Verified | Email normalization, unique signup and password validation. `test_accounts.py`. |
| UC02 | Log in | F35 | Verified core | Authentication and safe redirects are covered. A local Chrome run verified both remember-me variants across browser restart. |
| UC03 | Log out | F35 | Verified | Session clearing and protected-page behavior. `test_accounts.py`. |
| UC04 | Update profile and budgeting preferences | F36 | Planned · MUST gap | The account page is display-only for profile and preferences. |
| UC05 | Create a monthly budget period | F01, F37 | Verified | Owned calendar-month creation, starting funds, tracking start and duplicate prevention. `test_budget_periods.py`. |
| UC06 | View or switch budget period | F37 | Verified | Owned workspace context and rejection of inaccessible periods. `test_budget_periods.py`, `test_dashboard.py`. |
| UC07 | Manage notification preferences | F38 | Planned | No preference form or save workflow. UC07 does not deliver alerts. |
| UC08 | Set up a monthly budget | F01, F02, F03 | Verified core | Suggested and custom entries, priority/minimum validation and locked setup. `test_budgets.py`, `test_pa4_integration.py`. |
| UC09 | Generate budget plans | F05 | Verified core | Three deterministic proposals, protected minima and exact funds conservation. `test_budget_rules.py`. Optional savings targets are UC29. |
| UC10 | Select and confirm a budget plan | F06 | Verified core | Ownership, MANUAL snapshot and locking are verified. The approved primary confirmation flow includes UC11 and creates the schedule atomically. |
| UC11 | Generate spending schedule | F07 | Verified included flow | Confirmation creates the initial dated schedule with exact splits. The existing explicit POST remains for retry-safe verification and repair. `test_expenses.py`. |
| UC12 | View planned spending schedule | F07 | Verified core | Original scheduled limits, clipped weeks and monthly amounts. `test_sprint4_budget_planning.py`. |
| UC13 | View expense plan | F07 | Verified core | Day, Month and Year expense views with weekly periods and Unknown/confirmed zero behavior. `test_expense_presentation.py`, `test_expenses.py`. |
| UC14 | View task due dates | F08, F12 | Verified core | Due dates and independent PAID/UNPAID controls in active Day and Month views. `test_expenses.py`. |
| UC15 | Check in a planned expense | F09 | Verified | Late and recorded-state handling, future rejection, and result routing. `test_expenses.py`. |
| UC16 | Record expense for planned task | F09, F10 | Verified core · wording conflict | Actual/planned modes, payload-checked retries and browser duplicate review are covered. The baseline alternatives conflate some of these paths. |
| UC17 | Confirm no expense | F09 | Verified | Explicit zero without a record, safe retries and protection of existing purchases. `test_expenses.py`. |
| UC18 | Record unexpected expense | F10, F11 | Verified core | Validation, duplicate handling and all four optional scope choices are covered. `test_expenses.py`. |
| UC19 | View expense history | F13 | Partial | History sorts newest-first and supports date ranges and totals. A range can still span multiple owned months. |
| UC20 | Edit expense record | F10, F13 | Verified | Owned edits, dates, amounts, eligible fields and updated totals. `test_expenses.py`. |
| UC21 | Delete expense record | F10, F13 | Verified | Deletion refreshes totals and returns a task to PENDING after its last transaction is removed. `test_expenses.py`. |
| UC22 | View monthly financial overview | F28, F29, F30, F31 | Verified core with limitations | KAN-73 adds category drill-down, a three-month trend, per-expense Month/Day progress and daily goals. The original unallocated-funds display differs from the revised layout. |
| UC23 | Adaptive budget recommendations | F16 | Verified | Rule-based guidance, provisional early signals and persisted read-only recommendations gated by readiness. `test_recommendations.py`. |
| UC24 | Explain recommendation and respond | F17 | Verified | HTML dismisses. Eligible API ACCEPT records status only. Stale or unsafe proposals conflict. `test_recommendations.py`. |
| UC25 | Check data completeness | F18 | Verified | Thresholds, schedule readiness and data integrity checks. `test_recommendations.py`. |
| UC26 | Review monthly budget | F19, F34 | Verified | Closed-month reliability and optional feedback, independent of personalization thresholds. `test_recommendations.py`. |
| UC27 | Customize budget plan | F06 | Verified | Separate MANUAL proposal, exact P0 and P1 protection, stale-save checks and planned savings as the remainder. `test_budget_customization.py`. |
| UC28 | Reuse prior-month planned expenses | F06 | Proposed Build 4 | No copy workflow for all or recurring-only planned expense settings. |
| UC29 | Allocate to a monthly savings target | F05 | Proposed Build 4 | User-entered targets and maximum-feasible results remain out of Build 3. |
| UC30 | Compare monthly spending | F30, F31 | Verified core with open policy | KAN-73 adds same-period comparison and six-month history. The implementation clamps shorter prior months to month-end and suppresses unsupported deltas. |
| UC31 | View payment reminders | F33 | Planned · MUST gap | No in-app reminder workflow. The reminder window is unspecified. |

## Build 4 Budget Planning coverage

| UC | Verified behavior on the KAN-83 package | KAN-88 cases |
| --- | --- | --- |
| UC10 and UC11 | Confirmation creates the initial schedule in the same transaction. A retry preserves the task IDs. | BP-39 |
| UC12 | The confirmed budget opens Day, Week, and Month views using original limits. The live Expense Planning calendar uses current limits. | BP-28, BP-40–43, BP-59–60 |
| UC28 | An empty editable month can copy all or recurring expense settings from the same owner's immediately preceding confirmed month. | BP-44–53 |
| UC29 | An optional monthly savings target respects allocation floors. An infeasible target reports the maximum, and customization and confirmation enforce the saved target. | BP-54–58 |

See the [Budget Planning case results](../testing/results/build-4/budget-planning/test-results.csv) and [Build 4 verification](../build4-verification.md).

## Build 4 KAN-92 acceptance

| UC | Current behavior |
| --- | --- |
| UC04 · F36 | Account Settings saves the registered email and preferred budget plan. Changing email requires the current password. |
| UC07 · F38 | The authenticated owner can save separate Dashboard and email payment reminder controls through a CSRF-protected Account Settings form. Email defaults to disabled. Notification settings and email language persist across sessions. The budget alerts preference remains stored. |
| UC13 and UC19 | Expense Planning offers Day, Month and Year views. History filters owned transactions by date range, keyword, category and type. |
| UC31 · F33 | The Dashboard lists upcoming unpaid scheduled bills in the selected owned period from today through today plus three Vietnam calendar days. The approved Build 4 email extension sends the same eligible bills across owned periods, including the next month when it intersects the window, through an external SMTP provider. |
| UC22 and UC30 | Equivalent calendar periods use the shorter prior-month boundary. Usable incomplete check-ins show a provisional delta with a warning. Positive unallocated funds and funding shortfalls are shown separately. |

UCS v1.2 specifies the in-app flow. The team approved scheduled email delivery
as a Build 4 extension under the existing UC07 and UC31 IDs. See the
[acceptance matrix](../testing/results/build-4/integration-acceptance/acceptance-matrix.md).

## Model relationships

- UC16 and UC17 extend UC15. UC20 and UC21 extend UC19.
- UC27 extends UC10. UC28 and UC29 extend UC08 and UC09, respectively, and are implemented in Build 4.
- UC30 extends UC22. UC23 includes UC25, and UC24 extends UC23.
- The approved primary relationship is UC10 includes UC11. The archived v1.2 diagrams and prose need synchronization with this decision.

## Traceability gaps

- The diagram labels UC11 and UC12 with F07 and labels UC14 with F08/F12. The Vision's F08 and the UC11 flow directly describe schedule generation. F08 → UC11 is a prose link that should be reconciled with the diagram. UC12 also views generated schedule data.
- F13 labels UC19–UC21 in the model. The Vision's F13 description duplicates unexpected spending from F11. The History behavior above follows UC19 and its extensions, with the incorrect Vision text recorded as an open issue.
- The model links F34 to UC26. Vision F34 also explicitly references UC22. F30/F31 link to UC22 and UC30 in both the model and prose, although their Build 3 implementation is incomplete.
- F04, F14, F15, F20, F21–F27 and F32 have no dedicated model label. UC08's minimum input does not specify reference ranges. UC23 covers F16 category observations and UC26 records feedback, leaving forecasting and future adaptation untraced. UC16/UC22 give over-budget context but no proactive alert flow. F21–F27 belong to a later shared-living extension.
- N01–N12 are cross-cutting and are not diagram links. See [quality requirement traceability](functional-requirements.md#non-functional-requirements) for representative review mappings.

See the [baseline review](baseline-review.md) for source conflicts and the [PA4 component testing scope](../pa4-test-coverage-matrix.md) for system-test planning.
