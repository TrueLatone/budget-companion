# Build 4 Beta release scope

The intended prerelease remains **Budget Companion – Build 4 Beta**, tag `v0.4.0-beta`.

| Scope | Disposition |
| --- | --- |
| KAN94-F01 and F02 | Fixed and verified locally. Repeat Budget amount, viewport and status checks on the approved hosted candidate. |
| KAN94-F03 | Recommendation interface labels, navigation, feedback flashes and error frame fixed and verified locally. Generated guidance, completeness explanations and saved Recommendation text retain their source language. Full localization of those data-driven messages is deferred for a separate scoped change. |
| KAN94-F04 | Not reproduced in candidate retests. Preserve the original redirect, missing Location header and unconfirmed cause. |
| KAN94-F05 | Repeated schedule reads reduced locally. Hosted latency and the complete smoke rerun on the final source are release blockers pending an approved deploy. |
| KAN-98 | Reviewed PR #36 source `b10a7815596a1b4523c9f7fedb87b2f796c32801` and integrated its focused Expense History changes locally, preserving author and original commit reference. Its date-range and task-total scopes are presented separately. The calculations retain their existing semantics. The follow-up reused the existing scroll wrapper for both History tables after the 320 px browser check found page overflow. The same 200 VND range and 500 VND task entries remain readable, with both tables scrolling independently. [Before](automated/history-browser-before.csv) · [Retest](automated/history-browser.csv) |
| KAN-99 B005 | Previously resolved with passing original retest. |
| KAN-90 historical case closure | Original case-level evidence unavailable. |
| Render Free | Accepted staging limitations include idle wake, ephemeral filesystem, no shell or pre-deploy command, SMTP restrictions and separately billed cron. |
| PA5 and email | KAN-100 and project-wide automation consolidation remain deferred PA5. External SMTP verification, recurring scheduler and publication require separate approval. |

Remote main remains `2dee94125b0e64d9c69076777ef65d00b095af70`. PR #35 remains at `9fa488a0df27a4a29197ba7397dc45033dcfafff`. KAN-98 was In Progress at review time. Its submission is one authored commit affecting Expense History, two tests and two documentation files. The local cherry-pick preserves that author. [PR #35](https://github.com/TrueLatone/budget-companion/pull/35) · [KAN-98 PR #36](https://github.com/TrueLatone/budget-companion/pull/36) · [KAN-98 Jira](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-98)

Existing Budget, Expense, Dashboard, Recommendation and PostgreSQL contributions retain their prior evidence history. KAN-99 acceptance and original screenshots are attributed to Thiện Nguyễn. KAN-98 History scope and order changes are attributed to GitHub contributor `phannguyentuananh321`.
