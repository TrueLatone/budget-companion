# Deployment limitations and release scope

| Area | Actual state | Remaining action |
| --- | --- | --- |
| Hosted web and database | Render public HTTPS, both hosted health endpoints and the connection to live Supabase passed after correcting the rejected runtime credential. | Keep the deployed revision and approved staging configuration pinned for review. [Hosted evidence](hosted-staging/README.md) |
| Linux runtime | Actual Render Gunicorn startup is recorded. | Full provider build output remains outstanding. Post-fix health and the same-revision restart are verified. |
| Hosted smoke | The full run passed 16/18. The original DEP-15 and DEP-18 failures are preserved alongside both passing retests. | Decide whether the measured Expense schedule latency requires a release change. |
| Render Free | Idle spin-down and loading page can delay ingress. The service has an ephemeral filesystem, no shell or pre-deploy command, and SMTP ports 25, 465 and 587 blocked. | Use Supabase for persistence. Restart evidence is captured. The observed probes had a warm first response, so the idle-wake duration remains unmeasured. [Render Free](https://render.com/docs/free) · [Render deploys](https://render.com/docs/deploys#pre-deploy-command) |
| External email and scheduler | Mocked delivery and deduplication passed. Render cron is separately billed. | Approve an external provider, synthetic inbox and separate one-shot runtime before real delivery. Authorize recurring activation separately. [Render cron](https://render.com/docs/cronjobs#compute-plans-and-billing) |
| KAN-98 and KAN-99 | KAN-98 has no submitted deliverable. KAN-99 submitted acceptance records and three cross-module UI findings. | Decide whether any follow-ups are release blockers. [Component scope](hosted-staging/component-release-scope.md) |
| KAN-100 and KAN-102 | KAN-100 has a preserved local Cypress draft. KAN-102 component tooling is integrated. | Keep wider PA5 runner and coverage consolidation outside this staging handoff. |
