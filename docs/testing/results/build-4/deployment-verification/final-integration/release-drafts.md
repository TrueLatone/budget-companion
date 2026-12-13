# PR #35, release and Jira drafts

## PR #35 description update

Prepares Budget Companion Build 4 Beta from the existing KAN-94 staging branch. Retains Thiện Nguyễn’s KAN-99 Dashboard and Workspace acceptance, fixes 320 px Budget overflow and EN/VI plan statuses, localizes the Recommendation interface and batches Expense Schedule reads. The reviewed KAN-98 History contribution from PR #36 is included locally with its original author attribution.

The local candidate passed 863 SQLite tests with seven PostgreSQL-only skips and retained all 863 baseline IDs. The affected PostgreSQL run passed 464 tests. Recommendation Cypress passed 36/36, Dashboard pytest 51/51, and both the Budget and Dashboard browser matrices passed 16/16. [Regression evidence](regression-summary.md)

The historical Render deployment at `9fa488a0df27a4a29197ba7397dc45033dcfafff` retains its 16/18 full run and passing DEP-15 and DEP-18 retests. The separate live Supabase staging schema remains at `19a01e000005`. The revised production tree requires an approved manual deploy and its own hosted verification. [Candidate evidence](README.md) · [Deployment plan](render-redeployment.md) · [PR #35](https://github.com/TrueLatone/budget-companion/pull/35)

## Proposed Build 4 Beta release notes

- **Budget Companion – Build 4 Beta**, proposed tag `v0.4.0-beta`.
- Budget Planning preserves large values at mobile widths and supports EN/VI plan-status labels. Recommendations uses the selected language for its interface. Generated and saved guidance retains its source language.
- Expense History separates date-range totals from whole-task totals. Expense Schedule batches its authorized data reads. Dashboard retains the KAN-92 comparison, provisional and funding rules.
- Staging uses Gunicorn and verified TLS to the separate Supabase database. The new revision requires hosted acceptance before publication. External email and recurring activation remain separately authorized.
- Thanks to Thiện Nguyễn for KAN-99, the KAN-98 author for the reviewed History changes, and the original component contributors.

## Suggested KAN-94 Jira completion comment

Prepared the local Build 4 Beta candidate and preserved the original KAN-94 hosted evidence, live Supabase checks, KAN-99 acceptance and KAN-98 author attribution. BP-39 did not recur in the tested candidate and its original cause remains unconfirmed. The revised application requires an approved manual Render deploy, full hosted smoke and targeted responsive, localization and Expense Schedule checks before publication. [PR #35](https://github.com/TrueLatone/budget-companion/pull/35) · [Candidate evidence](README.md) · [Hosted plan](render-redeployment.md)
