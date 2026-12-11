# Deliverable inventory

Git fetched the remote branch heads and the exact PR #31 ref into the isolated clone. GitHub's latest pull requests end at #32. Jira issue fields, attachments and Web links were checked for KAN-95, KAN-97, KAN-99, KAN-100, KAN-101 and KAN-102. Each had zero comments and zero Web links at review time.

| Task | Member | Requirement | Submission found |
| --- | --- | --- | --- |
| [KAN-95](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-95) | Nhan | Budget constraints, UC28, UC29 and schedule generation on PostgreSQL | Workbook v1.5 and pytest log on Jira. Verified member source `810ba4e262319a7917be1737d47e9729da60a3f2`. No new branch, PR or code patch surfaced. |
| [KAN-97](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-97) | Anh Phan Nguyễn Tuấn | PostgreSQL transaction, duplicate, concurrency, rollback and integrity evidence | Jira In Review. No new branch, PR, attachment, test script or result surfaced. Earlier [PR #28](https://github.com/TrueLatone/budget-companion/pull/28) covers KAN-84 and KAN-89. |
| [KAN-99](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-99) | Thiện Nguyễn | Dashboard comparison, unallocated funds, shared navigation, localization and responsive acceptance | Jira To Do. No new branch, PR, attachment, screenshots or result surfaced. Earlier [PR #27](https://github.com/TrueLatone/budget-companion/pull/27) covers KAN-85. |
| [KAN-100](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-100) | Thiện Nguyễn | Shared Cypress commands, selectors, data isolation, core workflows and reporting | The current checkout contains a local root-level Cypress draft and prior evidence. No KAN-100 PR or Jira attachment surfaced. |
| [KAN-101](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-101) | Tiết Trọng Khiêm | Validate Recommendation rules, readiness, thresholds, feedback and financial isolation | [PR #31](https://github.com/TrueLatone/budget-companion/pull/31), branch `feat/KAN-101,KAN-102`, [source commit 094fdd2](https://github.com/TrueLatone/budget-companion/commit/094fdd2d8c1b022044cf73f68eaea950d2541107), Jira verification Markdown and screenshot. |
| [KAN-102](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-102) | Tiết Trọng Khiêm | Reusable testing roles and separate unit, system, function and applicable JavaScript coverage | Same PR and branch. Jira coverage Markdown and screenshot. Recommendation-only scope. |

## KAN-95 evidence

The workbook's four sheets contain a summary, defect history, case outcomes and UI captures. It reports all 60 registered Budget Planning cases passed. The raw log records 72 focused pytest nodes running against isolated copies of a migrated PostgreSQL 16.2 database at Alembic `19a01e000005`, nine Chromium checks and a separate handoff probe. Both replayed submissions redirected and exactly one 12,785 VND expense persisted. An unknown task returned 404. The log separately reports 769 default-fixture SQLite passes. Case IDs and execution totals overlap. [Workbook v1.5](https://clc-team-sv4ti5es.atlassian.net/rest/api/3/attachment/content/10305) · [PostgreSQL log](https://clc-team-sv4ti5es.atlassian.net/rest/api/3/attachment/content/10304)

The command uses the existing `tests/test_sprint4_budget_planning.py`, `tests/test_monthly_setup_reuse.py`, selected nodes from `tests/test_pa4_integration.py` and `tests/test_budget_customization.py`, and `tests/test_planning_revision.py`. The member report names `kan95_pg_fixture` and `check-browser.cjs`. The Jira uploads contain the execution output and UI captures. Copies of those two scripts and the raw member JUnit XML were unavailable. Nhan reported zero compatibility fixes. [Member source commit](https://github.com/TrueLatone/budget-companion/commit/810ba4e262319a7917be1737d47e9729da60a3f2) · [Planning implementation from PR #26](https://github.com/TrueLatone/budget-companion/pull/26)

## PR #31 file inventory

| File | Review |
| --- | --- |
| `app/modules/recommendations/rules.py` | Corrects zero-change P1 overspend rationale. Keeps the P1 minimum explanation for reductions blocked by the floor. |
| `tests/test_recommendations.py` | Adds 42 parameterized nodes for thresholds, prioritization, funding, readiness, feedback cutoffs and report provenance. |
| `tools/recommendations/cypress/specs/recommendations.cy.js` | 36 browser scenarios, including financial snapshots, real CSRF and P1 rationale through API and UI. |
| `tools/recommendations/cypress/cypress.config.cjs` | Component spec discovery, fixture token, JUnit and browser result counts. |
| `tools/recommendations/cypress/package.json` | Cypress 16.5.0 and Electron entry point. |
| `tools/recommendations/cypress/package-lock.json` | Locked dependency tree used by `npm ci`. |
| `tools/recommendations/cypress/.gitignore` | Component dependency and Cypress output exclusions. |
| `tools/recommendations/server_fixture.py` | Disposable SQLite, synthetic scenarios, controlled Recommendation clock, financial snapshots and loopback test routes. |
| `tools/recommendations/coverage.py` | Separate unit, system and regression measurements, report rebuilds and provenance. |
| `tools/recommendations/requirements.txt` | Optional `coverage==7.18.0` dependency. |
| `tools/recommendations/testing-agents.md` | Design prompt, execution and reporting instructions. |

Khiêm reported 56 unit passes inside 185 Recommendation regression passes, plus 36 Cypress passes. The submitted report uses parent `6b283d2ecd0c0a5ba233df13bd76eb8471c94841` plus the Recommendation patch. The Git source reviewed in this round is the immutable PR head. The Jira reports cite companion CSVs, use-case excerpt and raw coverage files that were not included in the Jira uploads or PR. The integrated retest evidence is recorded separately. [KAN-101 verification](https://clc-team-sv4ti5es.atlassian.net/rest/api/3/attachment/content/10300) · [KAN-102 coverage](https://clc-team-sv4ti5es.atlassian.net/rest/api/3/attachment/content/10301) · [PR #31 files](https://github.com/TrueLatone/budget-companion/pull/31/files)
