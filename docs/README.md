# Budget Companion documentation

This repository contains the public technical documentation for the PA4 submission. Official academic artifacts, assignment revision histories, internal management records, and supporting evidence are maintained separately in restricted project storage.

## PA4 artifact index

| Official artifact | Reviewed baseline | Public technical reference |
| --- | --- | --- |
| Vision Document | v1.2 · 27 November 2026 | [Functional and quality requirements](requirements/functional-requirements.md) |
| Use-Case Specification and embedded model | v1.2 · 27 November 2026 | [UC01–UC31 and Feature–UC mapping](requirements/use-case-index.md) |
| Software Development Plan | v1.2 · 27 November 2026 | [Roadmap and release scope](management/README.md) |

See the [baseline review](requirements/baseline-review.md) for unresolved requirements and differences from the reviewed Build 3 code. The revised academic SAD is tracked separately.

## Public repository documentation

| Area | Public documentation |
| --- | --- |
| Management | [Project roadmap and release scope](management/README.md) |
| Requirements | [Requirements baseline v1.2](requirements/README.md) |
| Architecture | [Initial design](architecture/architecture.md), [API contracts](architecture/api-contracts.md), [database design](architecture/database-design.md), and [entity dictionary](architecture/entity-dictionary.md) |
| Diagrams | [Requirements diagrams](requirements/diagrams/) and [architecture diagrams](architecture/diagrams/) |
| Technical decisions | [Technology stack](decisions/tech_stack.md) and [component notes](architecture/components/) |
| UI design | [UI design notes](ui-design/README.md) |
| Testing | [Testing guide](testing/README.md), [Build 3 component workspaces](testing/results/build-3/), [Build 4 Budget Planning workspace](testing/results/build-4/), and [pytest guide](../tests/README.md) |

[Build 1 verification](build1-verification.md), the [Build 2 retrospective](build2-retrospective.md), and [Build 3 verification](build3-verification.md) summarize verified technical behavior and its limits. The [PA4 testing scope](pa4-test-coverage-matrix.md) maps component workspaces to use-case IDs.

The [Build 4 Budget Planning verification](build4-verification.md) records the KAN-83 implementation and KAN-88 run. See [Budget Planning component notes](architecture/components/kan83-budget-planning.md) for the reuse, savings-target, and original-schedule contracts.

Use the [documentation changelog](CHANGELOG.md) for changes to this documentation. The [software changelog](../CHANGELOG.md) records application builds.
