# PA4 component testing scope

Use the official Use-Case Specification and case inventory in restricted project storage to confirm expected behavior and count designed cases. The [v1.2 use-case index](requirements/use-case-index.md) lists UC01–UC31.
The design minimum is **155 functional cases** across all 31 use cases. Include
planned flows in design coverage and record unavailable execution as NOT RUN
with the reason. The public component mappings support planning.

| Workspace | Use cases |
| --- | --- |
| [Account and period](testing/results/build-3/account-and-period/) | UC01–UC07, UC31 (planned) |
| [Budget planning](testing/results/build-3/budget-planning/) | UC08–UC12, UC27–UC29 (UC28/UC29 proposed) |
| [Expense and check-in](testing/results/build-3/expense-and-checkin/) | UC11–UC21, including schedule handoff |
| [Dashboard](testing/results/build-3/dashboard/) | UC22, UC30 and supporting UC06 navigation coverage |
| [Recommendation](testing/results/build-3/recommendation/) | UC23–UC26 |
| [Integration](testing/results/build-3/integration/) | Applicable IDs for each cross-component workflow |

Use the [testing workflow](testing/README.md) to record the case ID, tested commit, result and approved evidence. Count unique case IDs for the selected execution and retain earlier outcomes for retests. Keep pytest node totals distinct from the number of designed PA4 cases. The [Build 3 verification summary](build3-verification.md) records earlier regression and browser checks.

The Account contribution preserves five designs each for UC01–UC04, UC07 and UC31. Retain existing UC05 and UC06 designs and reconcile overlaps with Budget Planning and Dashboard. For UC11 and UC12, distinguish automatic creation, legacy recovery, the original schedule and active Expense tracking. The restricted consolidation workbook records duplicates and supporting journeys without adding them to the primary design count.
