# KAN-82 local Notification Preferences verification

The 4 December 2026 run started from UC04 commit
`ca575cfc0c0b04ac1d3b7c16298e0ec00c1c5902` on
`feature/KAN-82-account-management`. UC07 and Vision F38 specify two saved
categories, budget alerts and recurring-expense reminders. The submitted UI
design covers the other core screens, so the new section follows the existing
Account layout. The KAN-81 case designs supplied the acceptance scenarios.
[KAN-75](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-75) ·
[KAN-69](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-69) ·
[KAN-81](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-81)

| Case | Observed result | Automated evidence |
| --- | --- | --- |
| TC-UC07-01 | PASS. A disabled budget-alert selection saved as enabled and reloaded correctly. | `test_notification_choices_save_independently_and_preserve_profile_and_month` |
| TC-UC07-02 | PASS. An enabled recurring-expense reminder saved as disabled. Both disabled selections persisted through sign-out and sign-in. | `test_notification_choices_save_independently_and_preserve_profile_and_month`, `test_unchecked_notification_defaults_can_both_be_disabled_and_persist_after_login` |
| TC-UC07-03 | PASS. Both choices saved independently while retaining the profile, preferred plan, monthly funds, and the other account's settings. | `test_notification_choices_save_independently_and_preserve_profile_and_month` |
| TC-UC07-04 | PASS. Opening and leaving preserved saved selections. Accounts without a preference row showed both defaults enabled without creating a row on view. | `test_existing_notification_selections_are_preserved_when_leaving_without_saving`, `test_notification_defaults_are_enabled_and_opening_settings_does_not_create_a_row` |
| TC-UC07-05 | PASS. Malformed, duplicate, and unsupported values were rejected. A simulated save failure rolled back both writes and a retry succeeded. | `test_invalid_notification_submission_preserves_saved_settings`, `test_empty_notification_post_does_not_disable_preferences`, `test_notification_save_failure_rolls_back_and_can_retry` |

Authentication, invalid and cross-session CSRF tokens, and a forged owner ID
were covered by the Account tests. The existing profile and expired-logout
tests remained in the suite.

## Local evidence

- Python 3.14.6 ran 78 focused tests across Account, localization, and Budget
  Period, including all 37 Account cases. All 723 full regression tests passed
  with 376 warnings, matching the starting warning count. Collection retained
  all 707 starting test IDs and added 16 Account cases.
- Chrome 158.0.8127.38 passed 15 checks, including Workspace entry, native
  checkbox saves, persistence across login, account isolation, UC04 cancel,
  expired logout, and keyboard and layout checks at 320, 390, 768 and 1440 px
  in EN and VI. Local synthetic screenshots are
  `notifications-en-desktop.png` and `notifications-vi-mobile.png`.
- Automated and browser runs used disposable SQLite. The browser fixture
  migrated a fresh database to `19a01e000004`. The model and migration files
  matched the starting commit.

## Remaining integration

UC07 stores choices in `UserPreference`. Any enforcement of
`budget_alerts_enabled` belongs to the approved alert scope. UC31 still needs
reminder-window and eligibility rules and a decision on how its in-app view
applies `payment_reminders_enabled`. Delivery and scheduling are separate scope.
