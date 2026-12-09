# KAN-92 Build 4 integration acceptance

Verification ran on **9 December 2026, Vietnam time**, against the integrated
Build 4 baseline at `6b283d2` and the KAN-92 changes. Tests use synthetic data. The team confirmed the reminder
and Dashboard rules and approved scheduled email as an extension of UC07 and
UC31. The Flask command sends opt-in digests to the current registered address
and shares eligibility with the Dashboard. Email can include bills from the
next owned budget month within the same Vietnam date window. [Decision record](business-decisions.md) · [Acceptance matrix](acceptance-matrix.md)

| Verification | Result | Evidence |
| --- | --- | --- |
| ER-01–ER-17 | All 17 cases passed with mocked SMTP. The full focused run passed 49 tests. | [Case register](test-cases.csv) · [Actual results](test-results.csv) · [Focused log](automated/pytest-focused.log) · [JUnit XML](automated/pytest-focused.xml) |
| Final pytest regression | **769 passed**, with zero failures, errors or skips. The final source retains all 738 baseline IDs. | [Final review and provenance](final-review.md) · [Full log](automated/final-review/pytest-final.log) · [JUnit XML](automated/final-review/pytest-final.xml) |
| SQLite migration | Fresh database and upgrade from `19a01e000004` reached the single head `19a01e000005`. Existing accounts, settings and scheduled tasks were preserved. Offline PostgreSQL DDL compiled. | [Migration verification](migration-verification.md) |
| Disposable PostgreSQL 17.12 | Fresh and previous Build 4 migration passed. The CLI ran with mocked SMTP and suppressed the same-day repeat. | [PostgreSQL console](automated/postgres-verification.log) |
| Account Settings | Desktop English default and Vietnamese mobile opt-in passed, with independent controls, CSRF-enabled form submissions and persistence across reauthentication. | [English desktop](evidence/account-en-default.png) · [Vietnamese mobile](evidence/account-vi-mobile-opted-in.png) · [Browser log](automated/browser-smtp.log) |
| Existing cross-module browser cases | All eight cases passed, including schedule creation, check-ins and history changes, plan rounding and foreign Expense access. | [Case outcomes](evidence/cross-module/browser-results.json) · [Cross-module browser log](automated/browser-cross-module.log) |
| Dashboard reminder browser retest | The localized settings still control Dashboard visibility. Marking a bill paid through Expense Planning removes its reminder, and foreign periods return 404. | [Browser log](automated/browser-dashboard-reminders.log) · [Dashboard after payment](evidence/dashboard-reminders/reminders-after-payment.png) |
| Local SMTP capture | The application submitted two actual MIME messages over loopback. Both localized digests included the eligible next-month bill. The repeat run and opt-out produced no SMTP message. | [English message](evidence/loopback-reminder-en.eml) · [Vietnamese message](evidence/loopback-reminder-vi.eml) |
| Supabase test integration | KAN-93 covers configuration and validation on a separate Supabase test database. | [KAN-93](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-93) |
| Deployment and external SMTP inbox | KAN-94 covers release deployment, scheduled execution and external inbox verification. | [Scheduler handoff](kan-94-scheduler.md) |

The earlier integration execution remains available in the [initial full pytest log](automated/pytest-full.log) and [JUnit XML](automated/pytest-full.xml).

[Component design](../../../../architecture/components/kan92-payment-reminders.md) · [Reproduction](reproduction.md) · [Defects and retests](defects-and-retests.md) · [PA5 revision notes](pa5-revision-notes.md) · [GitHub and Jira review drafts](review-drafts.md)
