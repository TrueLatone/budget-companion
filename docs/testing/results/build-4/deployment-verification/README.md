# KAN-94 Build 4 deployment verification

Remote main was verified at 2dee94125b0e64d9c69076777ef65d00b095af70, Git tree 3c59acdda9b4be5a2fb042c270308e18ba6d2423. This workspace prepares a Build 4 candidate on feature/KAN-94-build4-deployment. It preserves PR #31 and #33 history and the combined acceptance evidence. [PR #34](https://github.com/TrueLatone/budget-companion/pull/34) · [Prior validation](../team-acceptance-1210/kan97-review.md)

Local production-mode HTTPS smoke passed all 18 cases, with a clean WSGI restart and a durable PostgreSQL 17.12 ledger. The [hosted staging evidence](hosted-staging/README.md) records the Render deployment separately. [PR #35](https://github.com/TrueLatone/budget-companion/pull/35)

| Record | Contents |
| --- | --- |
| [Deployment plan](deployment-plan.md) | Render Free, Railway fallback, install, migration, start, promotion and recovery |
| [Hosting evaluation](hosting-evaluation.md) | Official provider references, limits and decision |
| [Environment configuration](environment-configuration.md) | Secrets, TLS, host allowlist, cookies and connection pool |
| [Database deployment verification](database-deployment-verification.md) | Disposable PostgreSQL and the production role contract |
| [Live Supabase staging](live-supabase-staging/README.md) | Verified project identity, TLS, migration, role grants and capacity |
| [Hosted staging acceptance](hosted-staging/README.md) | Render revision, provider evidence, hosted smoke and release scope |
| [Final integration candidate](final-integration/README.md) | KAN-99 handoff, local fixes, KAN-98 review and candidate redeployment gate |
| [Production startup verification](production-startup-verification.md) | WSGI, restart, application, browser and TLS observations |
| [Smoke cases](smoke-test-cases.csv) · [Smoke results](smoke-test-results.csv) | Local versus actual staging acceptance status |
| [Test execution](test-execution.md) | SQLite, PostgreSQL, browser and test ID counts |
| [Defects and retests](defects-and-retests.md) | Initial failures and actual retests |
| [Scheduler verification](scheduler-verification.md) | One-shot reminder design and mocked result |
| [Release readiness](release-readiness.md) · [Review drafts](review-drafts.md) | Planning score, pending access, PR and release notes drafts |
| [Automated](automated/) · [Browser evidence](evidence/) | Compact sanitized execution evidence and genuine synthetic captures |

## Render staging handoff

Render Free and a separate Supabase staging project are approved. The [staging handoff](render-staging-handoff.md) gives the local role and migration gate, exact Render Dashboard settings, and the hosted smoke command. [Review PR #35](https://github.com/TrueLatone/budget-companion/pull/35)
