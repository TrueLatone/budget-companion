# Documentation changelog

This log records changes to the public project documentation. Official academic documents and their revision histories are maintained separately in restricted project storage. The [software changelog](../CHANGELOG.md) records application builds.

## 2026-12-03 · Build 4 Budget Planning pytest rerun

- Added the focused and full regression logs to the [Build 4 Budget Planning workspace](testing/results/build-4/budget-planning/). The automated rerun passed 66 focused nodes and 657 full-suite nodes.

## 2026-12-01 · Build 4 Budget Planning (KAN-83 and KAN-88)

- Documented prior-month expense reuse, optional savings targets, and original schedule behavior in the [Budget Planning component notes](architecture/components/kan83-budget-planning.md).
- Added a [Build 4 Budget Planning test workspace](testing/results/build-4/budget-planning/) with 60 case results, defect retests, and reviewed browser and regression evidence. The Build 3 results retain their original statuses and evidence.

## 2026-11-28 · Requirements baseline v1.2 (KAN-75)

- Documented the 27 November 2026 Vision, Use-Case Specification and Software Development Plan v1.2 revisions. Recorded Vision priorities and quality requirements, the model's feature links, and the Build 3 and Build 4 planning targets.
- Synchronized the public use-case and PA4 testing indexes through UC31. UC28 covers prior-month expense reuse, UC29 covers a monthly savings target, UC30 covers same-period spending comparisons, and UC31 covers in-app payment reminders.
- Recorded unresolved History, scheduling, duplicate-submission and Dashboard differences. The API contracts continue to describe observed runtime behavior, with links to the applicable v1.2 requirements.
- Kept the Build 3 verification evidence tied to its original source revision. Product implementation, PA4 system-test completion and release status are tracked by their own records. See the [baseline review](requirements/baseline-review.md).

## 2026-11-27 · Public documentation and testing organization

- Grouped public implementation references under architecture, requirements, management, UI design and testing. Added a documentation index and spaces for reviewed architecture and requirements diagrams.
- Preserved the official PA1–PA3 originals and their provenance in restricted project storage.
- Retained technical build summaries and documented the scope of PA4 testing. Historical raw verification evidence and official testing records are maintained in restricted project storage.
- Added the pytest guide, four test and reporting templates, and six Build 3 component workspaces. The existing automated suite and fixtures retain their paths and behavior.
- Documented the privacy review required before committing future test evidence.

The [build verification reports and retrospective](README.md) describe the application behavior verified for each build.
