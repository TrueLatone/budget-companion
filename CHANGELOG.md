# Changelog

Dates use Asia/Bangkok (UTC+07). Build names describe milestones; they do not
imply that a GitHub Release or tag was published.

## KAN-94 deployment candidate ? 11 December 2026

- Prepared production WSGI, verified PostgreSQL TLS configuration, Render Free staging and a Railway fallback.
- Added an HTTP and browser smoke runner. All 18 cases passed in the local production-mode rehearsal, including restart persistence. The 848-pass SQLite regression retained all 841 previous IDs and selected PostgreSQL 17.12 verification passed 578 cases.
- Prepared a one-shot scheduler runbook and verified mocked delivery and same-day suppression. Hosted staging and external delivery require their own verification. [KAN-94 evidence](docs/testing/results/build-4/deployment-verification/README.md)

## KAN-93 PostgreSQL verification — 9 December 2026

- Added a scoped PostgreSQL acceptance harness and a disposable fallback for the ordinary pytest suite. The harness checks test target identity, protocol, migration state and exposure risks before synthetic fixture writes.
- Verified PostgreSQL 17.12 on the authorized Supabase test project through the Session pooler. A scoped default-privilege fix cleared the migration gate. All 15 acceptance cases passed and the database reached `19a01e000005`. The evidence preserves the IPv6 and access blockers, disposable results and handoffs. [KAN-93 evidence](docs/testing/results/build-4/supabase-verification/README.md)

## Build 4 integration acceptance — 9 December 2026

- KAN-92 adds opt-in scheduled English and Vietnamese email payment reminders to the independent Dashboard preference. The CLI sends to the registered address using the approved Vietnam calendar window and includes eligible bills across adjacent owned budget periods.
- Migration `19a01e000005` preserves saved preferences and financial rows. Per-bill, per-local-day delivery claims protect against overlapping runs and ambiguous SMTP outcomes.
- The team confirmed the Dashboard reminder window, same-period spending comparison, shorter-month cutoff, provisional warnings and funding presentation. See the [decision and verification records](docs/testing/results/build-4/integration-acceptance/README.md).
- Final review traced all 31 use cases and replayed the complete local pytest suite. All 769 tests passed, including every one of the 738 baseline node IDs. Supabase test integration is tracked in KAN-93. Deployment, scheduler activation and external inbox verification are tracked in KAN-94.

## Build 3 PA4 candidate — 28 November 2026

- Integrated KAN-73 Dashboard category details, three-month trends, six-month comparisons, and Day/Month progress. The Dashboard opens the matching Expense check-in for an owned task.
- Integrated Recommendation, Budget Planning and Expense testing from PRs #21–#23. The post-merge tracked suite passed 633 tests. The local Account contribution includes 15 passing cases and 15 planned cases.
- UC10 includes UC11 under the approved primary workflow. UC12 retains its original schedule. UC28 and UC29 remain proposed for Build 4.
- B002–B004 passed their retests. B005, cross-month History ranges and Vietnamese Rent labels remain open. See [verification and limitations](docs/build3-verification.md).

## Build 3 integration candidate — 26 November 2026

- Integrated `1656fc9` (KAN-71) and `d6cc3f1` (KAN-63), submitted
  in [PR #14](https://github.com/TrueLatone/budget-companion/pull/14): revised
  Budget setup, whole-thousand planning for new periods, customization, original
  schedule views, automatic confirmation/scheduling and Budget tests.
- Integrated `eaa30bd`, submitted in
  [PR #12](https://github.com/TrueLatone/budget-companion/pull/12): F18 sufficiency
  gating, stale ACCEPT protection and monthly feedback presentation. Merge
  `3092548` retains both members' histories.
- `bdb4825` (KAN-70) fixes omitted category controls rejecting valid custom
  expenses and removes migration recalculation of existing funding. Adds
  disposable migration-preservation and integrated acceptance regressions.
- The project lead approved automatic scheduling and threshold-based incomplete
  transaction handling on 26 November, superseding those two v1.1 contract clauses
  for this candidate. See [verification](docs/build3-verification.md).
- KAN-72/KAN-73 branches are missing; existing Expense defects and designed-case
  gaps remain. Main merge and Beta publication are pending review and owner work.

## Build 2 Core Alpha — retrospective, planned 15 November 2026

The latest main source before the milestone was `871aee6`, from 7 November:

- [PR #8](https://github.com/TrueLatone/budget-companion/pull/8), merge `df4d7eb`:
  KAN-38 recommendation logic/UI improvements (6 November).
- [PR #9](https://github.com/TrueLatone/budget-companion/pull/9), merge `8e1c75b`:
  KAN-39 recommendation experience (7 November).
- [PR #10](https://github.com/TrueLatone/budget-companion/pull/10), merge `1bec80c`:
  KAN-32 separate MANUAL draft, fixed P0, P1 minima, stale-form checks
  (7 November).
- [PR #11](https://github.com/TrueLatone/budget-companion/pull/11), merge `871aee6`:
  KAN-34/35 duplicate confirmation and Expense correction safeguards
  (7 November).

This documentation was prepared on 26 November. It does not backdate a Release.
See the [retrospective](docs/build2-retrospective.md) for evidence and limitations.

## Build 1 integration — 3 November 2026

- [PR #7](https://github.com/TrueLatone/budget-companion/pull/7), merge `4efb8f8`:
  authenticated Budget, Expense, Workspace/Dashboard and read-only analysis.
- Historical verification source `3d742a9`: 458 passed, as recorded at that time.
  [Original Build 1 evidence](docs/build1-verification.md) remains unchanged.
