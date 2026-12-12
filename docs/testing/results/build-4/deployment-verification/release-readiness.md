# KAN-94 release readiness

**57% planning completion.** Local readiness is demonstrated. Live staging and external delivery are open. Scores represent planning progress only.

| Deliverable | Weight | Earned | Evidence and completed work | Remaining and user action |
| --- | ---: | ---: | --- | --- |
| Integrated Build 4 | 25 | 24 | Verified main, exact tree and PR ancestry. Retained all 841 test IDs and exercised the combined candidate. [Regression](test-execution.md) | Confirm KAN-98 and KAN-99 scope before publication. Team decision required. |
| PostgreSQL and migration readiness | 15 | 10 | Disposable 17.12 TLS, schema and grants, exact Alembic head and recovery verified. [Database verification](database-deployment-verification.md) | Authorize the staging project and allow inspection of actual TLS legs, Data API, grants and capacity. |
| Deployment configuration | 15 | 13 | Production entry point, startup controls, Render manifest and Railway fallback prepared. Linux dependency resolution and local HTTPS WSGI tested. [Runbook](deployment-plan.md) | Approve the staging provider and verify Gunicorn boot in that provider. |
| Application hosting | 15 | 0 | A live hosting deployment was not executed. [Limitations](deployment-limitations.md) | Approve an account/project and staging origin. |
| Deployed smoke testing | 15 | 0 | All 18 cases passed locally. No credit awarded to cloud execution. [Local and staging matrix](smoke-test-results.csv) | Supply the authorized staging deployment, then execute the full smoke. |
| Email delivery and scheduler | 10 | 5 | Mocked production CLI, same-day duplicate protection and one-shot instructions. [Scheduler verification](scheduler-verification.md) | Approve an SMTP provider, sender, synthetic inbox and separate runtime before external verification and activation. |
| Release and deployment evidence | 5 | 5 | Evidence index, logs, screenshots and review, PR and release drafts prepared. [Drafts](review-drafts.md) | Review the draft and authorize branch publication separately. |

Continue with the exact manual sequence in the [staging runbook](deployment-plan.md) and [database preflight](database-deployment-verification.md). The suggested prerelease is Budget Companion – Build 4 Beta, tag v0.4.0-beta. Tagging depends on the release-scope decision.

## Staging approval ? 12 December 2026

Render Free and a separate Supabase staging project are approved. The operator configuration and first-migration gate have been rehearsed on disposable PostgreSQL. Cloud hosting, actual staging TLS and ACL readback, deployed smoke, external delivery and final release decisions remain unverified. The earlier planning score allocates no credit to those pending stages. [Approved staging handoff](render-staging-handoff.md)
