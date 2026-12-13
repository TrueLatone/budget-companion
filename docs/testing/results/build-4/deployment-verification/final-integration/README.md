# KAN-94 / KAN-99 Build 4 final integration

Local Build 4 Beta source `41b025104f15269db11de98b5cab0259e83cbc76` has a production tree that differs from the live Render revision `9fa488a0df27a4a29197ba7397dc45033dcfafff`. The candidate changes Budget and Recommendation presentation, Expense Schedule reads and Expense History scope. The verified staging schema, migration files and deployment configuration carry forward. [Production comparison](automated/production-source-diff.txt) · [PR #35](https://github.com/TrueLatone/budget-companion/pull/35)

| Evidence | Result |
| --- | --- |
| [KAN-99 handoff](kan99-handoff-review.md) | Original Dashboard and Workspace work and attribution preserved. Original reports identify five unavailable log/XML files and missing KAN-90 case-level evidence. |
| [Defect register](defect-register.csv) | F01 through F05, with original evidence, source causes, fix revision and disposition. |
| [Responsive retest](responsive-retest-results.csv) | Candidate Budget 16/16 and Dashboard/Workspace 16/16. At 320 px, Budget scroll width went from 354 px to 320 px in EN and VI while preserving 5 quadrillion VND. Original KAN-99 recorded 426/424 px on its own fixture. |
| [Localization retest](localization-retest-results.csv) | EN/VI Budget Draft and Recommendations from Workspace passed. Saved explanations and generated financial prose retain their source wording. |
| [Cross-module retests](cross-module-retest-results.csv) | Dashboard rules, Budget confirmation, Expense History scope and planned totals. |
| [Schedule latency](schedule-latency-review.md) | Deployed baseline 17.594 s and 16.219 s. Candidate PostgreSQL statement counts held at 49 across 9, 22 and 34 scheduled tasks. |
| [Regression](regression-summary.md) | Regression counts, test IDs, candidate execution and readiness. |
| [Release scope](release-scope-decisions.md) | Reviewed KAN-98 change, release gates, attribution and deferred work. |
| [Manual Render plan](render-redeployment.md) · [Release drafts](release-drafts.md) | Redeploy only after approval. PR #35 description, Build 4 notes and Jira comment are drafts. |

## Before and after

- Budget at 320 px EN [Before](evidence/before/budget-320-en.png) · [After](evidence/after/budget-320-en.png)
- Budget at 320 px VI [Before](evidence/before/budget-320-vi.png) · [After](evidence/after/budget-320-vi.png)
- Budget at 1440 px EN [Before](evidence/before/budget-1440-en.png) · [After](evidence/after/budget-1440-en.png)
- Budget Draft VI [Before](evidence/before/budget-draft-vi.png) · [After](evidence/after/budget-draft-vi.png)
- Recommendations EN [Before](evidence/before/recommendations-en.png) · [After](evidence/after/recommendations-en.png)
- Dashboard candidate [Desktop EN](evidence/after/dashboard-1440-en.png) · [Mobile VI](evidence/after/dashboard-320-vi.png)

The Playwright candidate run used Edge 159 and disposable synthetic fixtures. It checked selected Budget Period and breakdown state, document width, and mobile menu open and Escape with focus return. The Recommendations heading was checked through the Workspace sidebar. The reviewed KAN-98 History table verified 200 VND in range and 500 VND for the whole task in EN and VI at 320 and 1440 px. The mobile page width held at 320 px after applying the shared scroll wrapper. [History checks](automated/history-browser.csv) KAN-92 financial cases were also exercised by the existing regression suite. [Confirmed rules](../../integration-acceptance/business-decisions.md)

The prior deployment remains pinned. Its full hosted run was 16/18 with passing DEP-15 and DEP-18 focused retests. It retains the initial runtime authentication failure and authorized resolution. The current local candidate does not inherit those hosted passes. [Historical hosted evidence](../hosted-staging/README.md) · [Live Supabase](../live-supabase-staging/README.md)
