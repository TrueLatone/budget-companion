# Render hosted staging acceptance · 13 December 2026

Hosted origin [budget-companion.onrender.com](https://budget-companion.onrender.com/) · [PR #35](https://github.com/TrueLatone/budget-companion/pull/35)

The operator confirmed Render deployed `9fa488a0df27a4a29197ba7397dc45033dcfafff` with `/api/health/database` as its health path. The deployed production application and configuration match reviewed application `c707b580cfbea95e8d36c592d519edbc9a91890c`. The supplied Render excerpt shows Gunicorn 27.0.1 starting its `gthread` worker on port 10000. Full provider build output was not supplied. [Startup excerpt](render-startup.txt)

Public HTTPS passed hostname and platform CA verification over TLS 1.3. Both health endpoints returned HTTP 200 after the credential correction. Secure, HttpOnly and SameSite=Lax passed on the authenticated session. The synthetic account created on Render was found through the verified `bc_runtime` connection in the staging project. The KAN-93 connection was not used and no migrations or role provisioning ran during hosted acceptance. [Anonymous cookie check](anonymous-cookie.json) · [Runtime and data linkage](attempt-02-runtime-uri-check.json) · [Live staging verification](../live-supabase-staging/README.md)

## Hosted results

| Execution | Actual result |
| --- | --- |
| Initial hosted attempt | 2 passed, 1 failed, 15 blocked. DEP-02 returned app-level HTTP 503. Registration made no writes. [CSV](attempt-01-smoke.csv) · [Initial liveness](attempt-01-liveness.jsonl) |
| Full smoke after credential correction | 16 passed and 2 failed. Auth, ownership isolation, all core workflows, notification preferences, authenticated cookie security and both browser viewports passed. DEP-15 hit HTTP 502 during restart readback. DEP-18 hit a 20-second deadline on an expense schedule read. [CSV](attempt-02-smoke.csv) · [Health timeline](attempt-02-liveness.jsonl) |
| Focused DEP-15 and DEP-18 retests | Both passed on the same source revision using a fresh synthetic fixture. All 18 cases have passing evidence across the full run and targeted retests. [Retest timeline](attempt-04-focused-retests.jsonl) |
| Prior local run | 18/18 passed in the separate Waitress and PostgreSQL rehearsal. [Local results](../smoke-test-results.csv) |

Desktop and mobile authenticated Dashboard captures show the 20,001 VND synthetic ledger. The runner also rendered Budget, Expenses and Recommendations at both viewports. [Desktop](dashboard-desktop.png) · [Mobile](dashboard-mobile.png) · [Public desktop](landing-desktop.png) · [Public mobile](landing-mobile.png)

## Defects and retests

- The stored Render URI matched the staging pooler and login, and Supabase rejected its password. The operator authorized one rotation of the existing `bc_runtime` password after confirming the original was unavailable. Readback preserved the same role, grants, TLS and Alembic head. Render redeployed the same SHA with the new runtime password and returned the expected database payload. [Initial diagnosis](attempt-01-runtime-uri-check.json) · [Rotation evidence](runtime-password-rotation.json)
- On the first restart, the client 502 and Render's Gunicorn TERM entry occurred in the same second. The app logged a Dashboard 200 during worker exit, and DEP-16 subsequently used the same authenticated session. The timing supports an interruption during Render's instance handoff. The exact gateway response path was unavailable. On the retest, the operator confirmed the same SHA was Live and the old Gunicorn master had shut down. Both health routes, the original signed session and the same 20,001 VND ledger passed readback. [First restart excerpt](render-first-restart.txt) · [Render deploy lifecycle](https://render.com/docs/deploys#zero-downtime-deploys)
- DEP-18 received a server-side 400 for missing CSRF. The subsequent schedule GET completed in the app log after the client's 20-second deadline. The negative-amount check and ledger read were never recorded in that attempt. The excerpt cannot isolate how much time was spent inside the application versus between it and the client. The first focused attempt reproduced the 20-second schedule timeout during synthetic setup. A disposable SQLite profile of the same day-view route recorded 145 SQL statements for 22 scheduled tasks, compared with 93 for nine tasks. Repeated task queries are a demonstrated application-side latency contributor. The exact time spent in hosted PostgreSQL versus ingress remains unmeasured. A second focused retest uses the session CSRF token from `/account`, keeping the actual invalid submissions and the ledger assertion at the original 20-second timeout. Its one fixture schedule read had a 40-second deadline and completed in 16.078 seconds. Both invalid submissions returned HTTP 400, and the Dashboard retained 20,001 VND. [Reproduced timeout](attempt-03-fixture.jsonl) · [Disposable query profile](../automated/expense-schedule-query-profile.json) [Validation log excerpt](render-validation-timeout.txt)

## Startup and Render Free limits

The first liveness requests took 0.250 seconds on the initial attempt, 0.532 seconds after the credential correction and 0.781 seconds immediately after the first manual restart was reported Live. Each returned the expected JSON on the first attempt. No idle spin-down or loading response was observed during these probes. The first liveness probe after the second restart took 0.766 seconds. The restart handoff produced a later 502, as recorded above.

Free web services spin down after 15 idle minutes and can show a loading page during wake-up. The filesystem is ephemeral. Shell access and pre-deploy commands are unavailable, SMTP ports 25, 465 and 587 are blocked, and cron is separately billed. External email verification and recurring jobs are outside this acceptance. [Render Free](https://render.com/docs/free) · [Render deploys](https://render.com/docs/deploys#pre-deploy-command) · [Render cron](https://render.com/docs/cronjobs#compute-plans-and-billing)

[KAN-98 and KAN-99 release scope](component-release-scope.md) · [Release readiness](../release-readiness.md) · [PR and release notes drafts](../review-drafts.md)
