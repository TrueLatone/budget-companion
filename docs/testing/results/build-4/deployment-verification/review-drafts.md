# Review drafts

## PR #35 evidence update

**KAN-94 · Build 4 deployment candidate**

PR #35 targets `main` from `feature/KAN-94-build4-deployment`. Render served deploy `9fa488a0df27a4a29197ba7397dc45033dcfafff` at `https://budget-companion.onrender.com`. Its production application matches reviewed revision `c707b580cfbea95e8d36c592d519edbc9a91890c`. The published handoff regression passed 856 SQLite cases with seven PostgreSQL-only skips and retained all 841 original IDs. The earlier local production HTTPS smoke passed 18/18. [PR #35](https://github.com/TrueLatone/budget-companion/pull/35) · [Regression](staging-handoff-verification.md)

The separate Supabase staging project is at `19a01e000005`, with 14 application tables, 74 validated constraints, 41 valid indexes, both TLS legs verified and least-privileged runtime access. The operator authorized one rotation of the existing staging runtime password after PostgreSQL rejected the configured Render value. After redeploy, both hosted health checks passed and a read-only lookup found the Render-created synthetic account in this project. [Live Supabase evidence](live-supabase-staging/README.md) · [Hosted acceptance](hosted-staging/README.md)

The full hosted run passed 16/18. DEP-15 hit a 502 during Render's restart handoff. DEP-18 timed out during an expense schedule read after the first invalid request was rejected. Their focused retests passed on the same SHA. The retests verified the signed session and 20,001 VND ledger after the prior worker had shut down, and both invalid forms returned 400 with the ledger unchanged. The original failures, screenshots and measured schedule latency are preserved. [Full hosted run](hosted-staging/attempt-02-smoke.csv) · [Retest timeline](hosted-staging/attempt-04-focused-retests.jsonl)

KAN-99 submitted Dashboard and Workspace acceptance and cross-module follow-ups. KAN-98 supplied no new deliverable. External email and recurring jobs remain deferred, and release publication still requires approval. [Component scope](hosted-staging/component-release-scope.md)

## Proposed Build 4 prerelease notes

**Budget Companion · Build 4 Beta**, proposed tag `v0.4.0-beta`.

- Budget Planning adds revised planning workflows and the plan-to-schedule handoff. Expense Records supports planned and unexpected transactions. Dashboard adds monthly and same-period analytics, and Recommendations evaluates recorded activity.
- Account preferences include opt-in payment reminders. Mocked delivery and same-day deduplication passed. External delivery and recurring activation are deferred.
- Render staging runs Gunicorn with the separate Supabase PostgreSQL project. Migrations and runtime use separate logins with hostname-verified TLS. Live staging is at Alembic `19a01e000005` with least-privileged runtime access.
- Hosted acceptance has passing evidence for all 18 cases across the full run and focused retests. The underlying single run passed 16/18 and retains the restart handoff 502 and schedule-read timeout. Local production smoke passed 18/18. The latest SQLite suite passed 856 tests with seven PostgreSQL-only skips, selected disposable PostgreSQL checks passed 578 and Recommendation Cypress passed 36/36. [Deployment evidence](README.md)
- KAN-99 Dashboard and Workspace checks passed on integrated main. The team still needs to decide release scope for narrow Budget overflow, bilingual labels, hosted expense-schedule latency and any required KAN-98 work. [Component scope](hosted-staging/component-release-scope.md)

Release link pending publication approval.
