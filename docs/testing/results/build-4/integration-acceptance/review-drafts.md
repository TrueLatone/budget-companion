# KAN-92 review drafts

## Local commits

- `d0c8cd1` · `feat(KAN-92): send opt-in scheduled payment reminders by email`
- `1c90743` · `test(KAN-92): verify reminder delivery, concurrency, and migrations`
- `docs(KAN-92): record Build 4 acceptance and KAN-94 scheduler handoff`

## Pull request title

KAN-92: Finalize Build 4 Integration and Email Payment Reminders

Base `main` · Head `feature/KAN-92-build4-integration`

## Pull request description

KAN-92 reviews all 31 Build 4 use cases, records the approved reminder and
Dashboard business rules and adds scheduled email delivery under UC07 and UC31.
Account Settings saves independent
Dashboard and email controls. Email starts disabled and uses the user's current
registered address and saved language for the digest.

The Flask CLI shares the Dashboard's Vietnam D+0–D+3 eligibility query and
includes bills from the next owned month when they fall within the window.
Migration `19a01e000005` adds the opt-in and durable per-bill daily claims.
Concurrent executions suppress repeat attempts. Definite SMTP rejection can
retry, and ambiguous outcomes retain the claim for reconciliation.

The final isolated run passed all 769 pytest cases, retaining all 738 baseline
test IDs. Verification also covered ER-01–ER-17, fresh and upgrade migration
paths on SQLite and disposable PostgreSQL, desktop and mobile Account Settings,
and two localized email captures over loopback SMTP. See
`docs/testing/results/build-4/integration-acceptance/` for the evidence package.

- **KAN-93** covers wiring Flask to a separate Supabase test database and validating migrations, schema constraints, persistence and configuration there. [KAN-93](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-93)
- **KAN-94** covers release-candidate deployment, deployed authentication and core workflow checks, scheduler activation at the proposed 08:00 Vietnam time, and external inbox verification. [KAN-94](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-94)

## Jira completion comment draft

KAN-92 implementation is ready for review. The acceptance matrix records the
approved Vietnam reminder window, owned-period behavior, legacy unpaid
handling, spending comparison rules and funding presentation. Build 4 now has
an independent email reminder opt-in and a scheduled Flask command. It sends
localized digests to the current registered address and deduplicates each bill
by Vietnam calendar day.

The final regression passed 769 tests, preserving all 738 baseline IDs.
ER-01–ER-17 passed. The evidence package includes the 31-use-case acceptance
matrix, SQLite and disposable PostgreSQL migration results, Account Settings
screenshots, local SMTP captures and PA5 revision notes. KAN-93 owns Supabase
test integration. KAN-94 owns deployment, scheduler activation and external
email verification.
