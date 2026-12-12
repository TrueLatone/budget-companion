# Review drafts

## Pull request draft

**KAN-94 · Prepare and verify the Build 4 deployment candidate**

Adds a production WSGI entry point, a least-privilege PostgreSQL and TLS configuration, the Render Free web manifest, a reusable HTTP/browser smoke suite and the staging/recovery runbook. Development and ordinary regression retain disposable SQLite.

Reviewed main is 2dee94125b0e64d9c69076777ef65d00b095af70, Git tree 3c59acdda9b4be5a2fb042c270308e18ba6d2423. The full regression passed 848 on SQLite, with seven PostgreSQL-only skips and all 841 baseline IDs retained. A selected disposable PostgreSQL 17.12 run passed 578 cases. See [test execution](test-execution.md) and [smoke test results](smoke-test-results.csv) for local production evidence.

Staging and real email require the separately approved hosting, database, provider and inbox. KAN-98 and KAN-99 release scope remains with the component owners. The branch is available locally for review.

## Suggested Jira evidence comment

Prepared the Build 4 deployment candidate at the verified main baseline and exercised production-mode WSGI over local HTTPS and PostgreSQL 17.12. The branch includes the Render setup, Railway fallback, database migration and least-privilege runbook, DEP-01 to DEP-18 smoke runner, and one-shot scheduler preparation. The documented cloud and inbox verification limitations remain open. [Deployment evidence index](README.md)

## Proposed GitHub prerelease

**Budget Companion ? Build 4 Beta** · proposed tag **v0.4.0-beta**. Build 3 used the prerelease tag v0.3.0-beta. [Existing Build 3 release](https://github.com/TrueLatone/budget-companion/releases/tag/v0.3.0-beta)

- Build 4 integrates the Budget Planning workflows and plan-to-schedule handoff, Expense check-in and transactional consistency, Dashboard analytics and Recommendation rules, account preferences, and opt-in email Payment Reminders.
- Supabase PostgreSQL support uses hostname-verified TLS and a reviewed role split. The original KAN-93 shared-test artifacts document a 14-table schema at Alembic 19a01e000005. PR #34 added guards for PostgreSQL test resets and protected disposable SQLite defaults.
- KAN-95, KAN-97, KAN-101 and KAN-102 contributions retain their history and evidence. The prior Recommendation Cypress run passed 36/36. The shared Cypress draft passed 12/15 as written; three localization assertions passed on a separate disposable retest.
- Use run-local.cmd for Windows and SQLite. Production uses wsgi:app, the pinned dependency set, Gunicorn and a separately authorized PostgreSQL target. Apply migrations once before promotion and keep reminders in a separate one-shot job.
- Local verification covered the 848-pass SQLite regression, 578 selected PostgreSQL 17.12 cases, a production WSGI HTTPS rehearsal and mocked email delivery. See the [local smoke results](smoke-test-results.csv). Staging, real external email and recurring activation remain pending.
- Confirm KAN-98/KAN-99 release scope, deployed smoke evidence and the operational handoff before tagging or publishing. KAN-100 and project-wide PA5 consolidation can follow separately.
