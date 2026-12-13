# KAN-94 release readiness

**93% planning completion as of 13 December 2026.** Render staging is functional and every acceptance case has passing evidence across the full hosted run and focused retests. One point remains reserved in deployed smoke because the single full run recorded two failures and the schedule latency remains visible. [Hosted staging evidence](hosted-staging/README.md)

| Deliverable | Weight | Earned | Evidence and remaining gate |
| --- | ---: | ---: | --- |
| Integrated Build 4 | 25 | 24 | PR #35 retains the 841 original test IDs. KAN-99 supplied Dashboard and Workspace acceptance. Release scope for KAN-98 and the cross-module KAN-99 findings remains open. [Scope review](hosted-staging/component-release-scope.md) |
| PostgreSQL and migration readiness | 15 | 15 | Live Supabase identity, both TLS legs, dedicated roles, least-privileged grants, capacity and one migration to `19a01e000005` verified. [Live staging](live-supabase-staging/README.md) |
| Deployment configuration | 15 | 15 | Render Gunicorn startup, exact deploy SHA, configured health path, trusted HTTPS and authenticated cookie flags verified. Secure runtime readback matched the staging account created from Render. [Hosted evidence](hosted-staging/README.md) |
| Application hosting | 15 | 15 | Verified public Render service, both health endpoints and persistent data on the separate staging database. The initial runtime credential problem was corrected and retested. [Runtime evidence](hosted-staging/attempt-02-runtime-uri-check.json) |
| Deployed smoke testing | 15 | 14 | The full hosted run passed 16/18. Both failed cases passed focused retests. The full result preserves the restart handoff 502 and schedule-read timeout. The prior local production run passed all 18. [Full hosted run](hosted-staging/attempt-02-smoke.csv) · [Retests](hosted-staging/attempt-04-focused-retests.jsonl) |
| Email delivery and scheduler | 10 | 5 | Mocked production CLI and same-day deduplication passed. External provider, inbox verification and scheduler authorization are deferred. [Scheduler verification](scheduler-verification.md) |
| Release and deployment evidence | 5 | 5 | Published review PR, startup and handoff excerpts, screenshots, live staging records, smoke results and release drafts are available. Full provider build output and the final release link remain outstanding. [PR #35](https://github.com/TrueLatone/budget-companion/pull/35) · [Drafts](review-drafts.md) |

The original Jira scope calls for an integrated release, a Flask deployment backed by Supabase if feasible, verified authentication and core workflows, and a release link with deployment evidence or documented limits. The staging deployment and core workflows have passing hosted evidence. Publication and the final release link await approval and a release-scope decision. [KAN-94](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-94)

The previous assessment scored 57% before live staging and 62% after standalone live Supabase verification. Hosted acceptance adds two points for deployment configuration, 15 for hosting and 14 for hosted smoke.
