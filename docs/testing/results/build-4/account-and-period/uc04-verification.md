# KAN-82 local Profile Management verification

The 4 December 2026 run started from local integration commit
`2e0b4c523c7d5ed25e2d19410ecc68aae67b3e1d` on
`feature/KAN-82-account-management`. The requirements sources were the submitted
v1.2 use cases and Vision F36, the PA4 UI design, and the KAN-81 Account test
cases in the submitted PA4 workbook. The design package has no dedicated
Profile screen, so the form follows the existing Account layout.
[KAN-75](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-75) ·
[KAN-69](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-69) ·
[KAN-81](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-81)

The specifications leave editable fields unnamed. The local implementation
uses `User.email` and `UserPreference.preferred_plan_type`. Changing the sign-in
email requires the current password. The page displays the active or latest
owned month’s funds as read-only. The preferred plan is saved as an account
setting. Plan generation continues to use its existing inputs. UC07 and UC31
are deferred.

| Case | Observed result | Automated evidence |
| --- | --- | --- |
| TC-UC04-01 | PASS. The normalized sign-in email persisted, the owner's credentials and month context were preserved, and the other account was untouched. | `test_profile_saves_normalized_email_with_current_password` |
| TC-UC04-02 | PASS. The preferred plan persisted and could be cleared. Monthly funds and notification flags retained their saved values. | `test_budget_preference_saves_and_clears_without_changing_funds_or_notifications` |
| TC-UC04-03 | PASS. Invalid email, duplicate email, unknown or empty preference, and missing or incorrect current password returned field feedback and preserved saved settings. | `test_profile_validation_leaves_saved_settings_unchanged` |
| TC-UC04-04 | PASS. Cancel reopened the saved profile and preference. | `test_cancel_profile_changes_renders_saved_settings_without_a_write` and Chrome |
| TC-UC04-05 | PASS. A simulated failure after flushing both edits rolled back both writes, displayed retry guidance, and allowed a successful retry. | `test_profile_save_failure_rolls_back_both_changes_and_can_retry` |
| TC-UC03-04 | PASS. A stale logout submission redirected to local sign-in, and protected routes still required authentication. Active logout rejected missing or invalid CSRF tokens. | `test_logout_with_expired_session_and_stale_token_redirects_to_local_login`, `test_active_logout_still_requires_valid_csrf`, and Chrome |

## Local evidence

- Python 3.14.6 with `requirements-verified.txt`. The Account, localization,
  and Budget Period suites passed 62 tests. The full regression passed all
  707 tests with 376 warnings, matching the warning count on the starting
  integration candidate. Collection kept all 694 baseline test IDs and added
  13 Account cases.
- Chrome 158.0.8127.38 passed the profile workflow through the Dashboard
  Account entry, validation and cancel, preference and email saves, sign-in
  with the updated address, and active and expired-session logout. It also
  passed keyboard and layout checks at 320, 390, 768 and 1440 px in EN and VI.
  Local synthetic screenshots are `account-en-desktop.png`,
  `account-vi-mobile.png` and `expired-session-login.png`.
- Automated and browser runs used disposable SQLite. The browser fixture
  migrated a fresh database to `19a01e000004`. The migration directory matched
  the starting commit.
