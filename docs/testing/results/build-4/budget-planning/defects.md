# Budget Planning defects

## UC12 original schedule unavailable on PR 19

| Defect detail | Value |
| --- | --- |
| Title | Original schedule returns HTTP 404 |
| Component | Budget Planning |
| Affected case and use case | BP-28 and BP-40–43 · UC12 schedule and UC11 handoff |
| Build version and commit SHA | PR #19 head `dd6779c` |
| Environment | Debian 13 and Flask test client with SQLite |

### Preconditions and test data

Use the D2 owned budget period and its confirmed Balanced plan.

### Reproduction steps

1. Open the confirmed Budget page and look for the original schedule link.
2. Request its original schedule route for Day, Week, and Month.
3. Compare original and current amounts after changing the fixture's current Food limit.

### Expected result

The confirmed Budget page opens the three original schedule views. A change to the tracked amount appears in Expense Planning while Budget's original schedule still shows the confirmed amount.

### Actual result

PR #19 omitted the original schedule route. The original schedule requests returned HTTP 404.

### Retest and resolution

**PASS on KAN-83.** All three views opened. The original Food limit was 90,000 VND and the adjusted live amount was 100,000 VND. The schedule-state and period tests passed. See the [screenshots](evidence/README.md#browser-results), [browser log](automated/browser-session.log), and [JUnit XML](automated/pytest-full-regression.xml).

## Build 3 defect retests

| Defect | Build 4 actual result | Evidence |
| --- | --- | --- |
| BP-D02 / BP-39 | **PASS** under the approved UC10-includes-UC11 flow. One confirmation created 34 tasks and zero actual expense records. A retry preserved all 34 IDs. | [JUnit XML](automated/pytest-full-regression.xml) |
| BP-D03 / BP-59 and BP-60 | **PASS.** Both schedules showed Tiền trọ in Vietnamese and Rent in English. Cinema displayed unchanged. | [Vietnamese original schedule](evidence/BP-59-original-vi.png) and [Vietnamese Expense Planning](evidence/BP-59-expense-vi.png) |

The original steps, environments, and results remain in the [Build 3 defect log](../../build-3/budget-planning/defects.md).
