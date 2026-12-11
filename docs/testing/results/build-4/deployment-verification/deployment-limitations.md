# Deployment limitations and release scope

| Area | Actual state | Remaining action |
| --- | --- | --- |
| Hosted web, HTTPS and real Supabase target | Local production-mode rehearsal only. No approved hosting project or deployment database access was available for the task. The GitHub repository listed zero deployment records and zero Environments. | Approve a staging provider, trust/topology and separate Supabase project. Run the target-specific preflight and staging deployment. |
| Linux runtime | Production Linux dependencies resolved. The actual WSGI run used Waitress on Windows behind a disposable TLS ingress. No Linux distro or Docker daemon was available. | Verify Gunicorn boot and readiness from the host deploy details. |
| Cloud smoke | No staging origin was provisioned. | Run DEP-01 to DEP-18 against the approved staging deployment. Provide an authorized restart mechanism if applicable. |
| External message and scheduler | The CLI and deduplication were verified with mocked transport. | Approve the provider and synthetic inbox, verify one external delivery and then authorize recurring activation separately. |
| KAN-98 | No new GitHub branch or matching-title PR, and no Jira attachment, comment or Web link surfaced. | Component owners decide whether a final Expense/cross-module change is required for release. |
| KAN-99 | No new GitHub branch or matching-title PR, and no Jira attachment, comment or Web link surfaced. | Component owners decide final Dashboard, shared UI and localization scope before publication. |
| KAN-100 and KAN-102 | KAN-100 has the preserved local Cypress draft and no new submitted artifact. KAN-102 component tooling is integrated. | Keep broader PA5 runner and coverage consolidation separate from staging preparation. |

[KAN-98](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-98) · [KAN-99](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-99) · [KAN-100](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-100)
