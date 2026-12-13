# KAN-98 and KAN-99 release scope · 13 December 2026

## KAN-98

Jira shows To Do. The current issue has no attachments, comments or web links. The GitHub searches surfaced no matching submission PR or remote branch. There is no submitted change to integrate. The release owner still needs to decide whether Expense or cross-module work is required for Build 4. [KAN-98](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-98)

## KAN-99

Jira shows Done. The new handoff archive and two Dashboard screenshots were reviewed against integrated main `2dee94125b0e64d9c69076777ef65d00b095af70`. The archive contains two handoff reports, browser result summaries and screenshots. It refers to the earlier implementation in PR #27 and the Expense B005 fix in PR #28. There is no patch or follow-up source revision in the submission. [KAN-99](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-99) · [PR #27](https://github.com/TrueLatone/budget-companion/pull/27) · [PR #28](https://github.com/TrueLatone/budget-companion/pull/28)

The submission reports 51/51 Dashboard pytest cases, 16/16 Dashboard and Workspace browser checks across eight viewport sizes in English and Vietnamese, and a final SQLite run of 834 passes and seven PostgreSQL-only skips. KAN-92 records the comparison and unallocated-funds decisions. KAN-90 is Done, with its individual case evidence unavailable for reconciliation. [KAN-92 business decisions](../../integration-acceptance/business-decisions.md)

| Finding in submitted evidence | Release assessment |
| --- | --- |
| One BP-39 GET `/expenses` redirected unexpectedly after plan confirmation. The submission's isolated, browser and full regression retests passed. | Cause remains unconfirmed. A targeted local run on the KAN-94 published revision passed. Hosted schedule handoff remains a separate check. |
| A 5 quadrillion VND amount overflowed the confirmed Budget plan at 320 px in both locales. | Candidate module templates and assets match the tested baseline. Decide whether this narrow-device behavior falls within the release gate. |
| Vietnamese Budget draft shows `GENERATED`. English Recommendations shows `Gợi ý chi tiêu`. | Both labels are still hard-coded in the candidate. Fix before release if the required acceptance includes complete bilingual coverage on those pages. |

The handoff supports Dashboard and Workspace acceptance with existing code. The cross-module findings need a release-scope decision. This review made no application source changes.
