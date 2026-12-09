# KAN-92 requirements acceptance matrix

All 31 UCS v1.2 use cases were reviewed against the integrated Build 4 source.
The matrix lists representative regression evidence for each case. Prior
behavior is carried forward where KAN-92 did not revise the acceptance rule.
See the [use-case index](../../../../requirements/use-case-index.md) for the
formal feature mappings and the [final suite results](automated/final-review/pytest-final.xml)
for exact test outcomes and parametrizations.

| Use case | Build 4 acceptance review | Representative regression evidence |
| --- | --- | --- |
| UC01 · Register | Registration validates input, normalizes email and stores a password hash. | `test_registration_normalizes_email_and_hashes_password` |
| UC02 · Log in | Valid credentials establish a session. Redirects stay within the application. | `test_login_and_logout`, `test_login_does_not_redirect_to_external_next_url` |
| UC03 · Log out | Active sessions require valid CSRF on logout. Protected pages require authentication. | `test_login_and_logout`, `test_active_logout_still_requires_valid_csrf` |
| UC04 · Update profile and budgeting preferences | Email changes require the current password. Saving preferred plan type preserves financial data and notification settings. | `test_profile_saves_normalized_email_with_current_password`, `test_budget_preference_saves_and_clears_without_changing_funds_or_notifications`, ER-17 |
| UC05 · Create a Budget Period | Month creation, tracking start and duplicate handling are covered. | `test_create_budget_month_accepts_zero_and_selects_it`, `test_create_month_accepts_mid_month_tracking_start`, `test_duplicate_budget_month_is_rejected` |
| UC06 · View or switch Budget Period | Navigation keeps the selected owned period and rejects foreign periods. | `test_workspace_navigation_preserves_owned_selected_month_on_all_four_pages`, `test_user_cannot_edit_or_select_another_users_period` |
| UC07 · Manage notification preferences | Confirmed independent Dashboard and email choices with persistence, ownership and CSRF. Email defaults to off. F32 remains a stored preference for future budget alerts. | ER-01–ER-03, ER-11, ER-13 and the Account Settings browser captures |
| UC08 · Set up a monthly budget | Selected and custom expense inputs are validated before plan generation. | `test_only_explicitly_selected_expenses_are_created`, `test_invalid_expense_leaves_existing_drafts_untouched` |
| UC09 · Generate budget plans | Three draft options remain available with protected allocations. The optional savings target is covered under UC29. | `test_BP_10_generate_three_draft_plans` and `tests/test_budget_rules.py` |
| UC10 · Select and confirm a budget plan | Confirmation is owned, atomic and includes initial schedule generation. | `test_BP_39_confirm_generates_schedule`, `test_confirmation_and_schedule_roll_back_together_and_allow_retry` |
| UC11 · Generate spending schedule | Confirmed allocations yield dated tasks with exact splits. Repeated scheduling preserves saved work. | `test_schedule_conserves_each_monthly_allocation_and_uses_canonical_dates`, `test_schedule_retry_preserves_transactions_adjustments_and_original_snapshot` |
| UC12 · View planned spending schedule | The original schedule uses the confirmed plan's initial limits. | `test_t2_budget_schedule_displays_original_not_adjusted_limits` |
| UC13 · View expense plan | Day, Month and Year views preserve the selected context and display check-in states. | `test_expenses_header_includes_day_month_year_view_switcher`, `test_calendar_distinguishes_actual_pending_no_expense_and_unrecorded` |
| UC14 · View task due dates | Dated bills appear within the calendar and payment status is independent of expense records. | `test_continuing_periods_and_due_dates_do_not_repeat_financial_totals`, `test_payment_status_is_independent_of_checkin_edit_and_delete` |
| UC15 · Check in a planned expense | Check-in uses the matching task and preserves replay handling. | `test_dashboard_day_progress_links_to_the_matching_expense_checkin`, `test_planned_checkin_replay_is_kept_to_one_transaction` |
| UC16 · Record planned expense | Actual purchases use current limits for comparison and preserve the canonical task. The v1.2 alternative-flow wording issue remains in traceability. | `test_multiple_planned_records_aggregate_against_current_limit`, `test_replayed_checkin_token_prompts_with_saved_details_and_writes_nothing` |
| UC17 · Confirm no expense | Confirmed zero is repeat-safe and preserves actuals. | `test_no_expense_is_explicit_repeat_safe_and_cannot_hide_actuals`, browser case TC-INT-IT02 |
| UC18 · Record unexpected expense | Valid entries preserve their optional impact scope and invalid entries preserve saved funds. | `tests/test_expenses.py`, `test_invalid_unexpected_expense_never_creates_funds_or_months` |
| UC19 · View expense history | Keyword, category, type and date filters operate on owned records. Explicit date ranges can span owned months. | `test_history_search_and_filter_by_keyword_category_and_type`, browser case TC-UC19-UI06 |
| UC20 · Edit expense record | Owned edits refresh actual totals and preserve the original budget. | `test_history_edit_updates_real_dashboard_totals_and_preserves_budget`, browser case TC-INT-IT05 |
| UC21 · Delete expense record | Deletion recomputes totals and resets a task after its last planned purchase is removed. | `test_deleting_final_planned_record_resets_to_pending_and_derives_unrecorded`, browser cases TC-INT-IT05 and TC-INT-IT03 |
| UC22 · View monthly financial overview | Confirmed positive unallocated funds and separate funding shortfall. Missing check-ins preserve the unknown balance treatment. | `test_savings_and_unallocated_funds_never_double_count_saved_plan`, `test_explicit_no_expense_and_recorded_status_enable_known_balance_only_when_complete` |
| UC23 · Adaptive budget recommendations | Qualified spending history can produce explained guidance from saved check-ins. | `test_kan65_f16_01_sufficient_recorded_expenses_generate_explained_guidance`, `test_kan65_ui_e2e_01_budget_expense_to_recommendations` |
| UC24 · Explain and respond | The decision updates recommendation state. Stale and unsafe proposals are rejected. | `test_accept_and_reject_only_change_recommendation_status`, `test_stale_recommendation_cannot_be_accepted_after_source_expense_changes` |
| UC25 · Check data completeness | F18 uses eligible history and includes invalid records in completeness accounting. | `test_kan65_f18_01_incomplete_transaction_is_reported_without_blocking_valid_history`, `test_kan65_f18_05_rate_gate_includes_invalid_records_in_denominator` |
| UC26 · Review monthly budget | Closed-month reliability and feedback retain their own rules. | `test_kan65_f19_06_closed_no_expense_month_is_complete_without_personalization`, `test_feedback_replay_upserts_only_owned_metadata` |
| UC27 · Customize a budget plan | MANUAL plans retain saved-snapshot checks and use the approved schedule handoff. | `test_f06_manual_confirm_requires_current_saved_snapshot`, `test_BP_21_confirm_custom_plan_1250000_savings` |
| UC28 · Reuse prior-month expenses | A qualifying owned month can copy all or recurring-only settings from its previous confirmed month. | `test_copy_confirmed_setup_into_empty_owned_month`, `test_reuse_respects_ownership_calendar_and_csrf` |
| UC29 · Allocate to a savings target | Optional savings targets respect the allocation floors and maximum feasible value. | `test_savings_goal_and_hints_through_budget_flow`, KAN-88 BP-54–BP-58 |
| UC30 · Compare monthly spending | Confirmed equivalent periods, shorter-month boundary and warnings for provisional results. | `test_dashboard_shorter_previous_month_uses_equal_days`, `test_dashboard_provisional_difference_and_warnings_are_localized` |
| UC31 · View payment reminders | Confirmed selected-period, ownership, Vietnam D+0–D+3 and eligibility rules. The approved extension sends opted-in email across owned periods. | UC31-01–UC31-05, ER-04–ER-17 and the Dashboard and loopback SMTP captures |

## Approved decisions and delivery assurance

| Requirement | Decision | Verification |
| --- | --- | --- |
| UC31 / F33 · Vietnam date and inclusive D+0–D+3 window | Confirmed | Dashboard midnight and boundary regressions. ER-04–ER-09 and the CLI Vietnam-midnight case. |
| UC31 / F33 · selected owned Dashboard period | Confirmed | UC31-05, cross-month and leap-year Dashboard regressions, ER-11 and ER-15. |
| UC31 / F33 · recurring and one-off, legacy unpaid status, exclusions | Confirmed | UC31-01–UC31-04 and ER-04–ER-09 plus the legacy-state case. |
| UC07 / F38 · retain original values and support independent email opt-in | Confirmed | ER-01–ER-03, ER-13, CSRF and ownership cases, desktop and mobile settings captures, previous Build 4 migration. |
| UC31 / F33 · scheduled email extension and current registered address | Approved Build 4 extension | ER-04–ER-05, ER-11, ER-14–ER-15, ER-17, localized loopback SMTP messages. The scheduler configuration is prepared for KAN-94. |
| UC31 / F33 · minimize data, no financial changes, dedup and failure handling | Approved Build 4 extension | ER-10–ER-12, ER-16, concurrent workers, revalidation, rejection, acknowledgment loss and database failure after SMTP acceptance. |
| UC30 / F30, F31 · equivalent calendar periods and shorter prior month | Confirmed | `test_dashboard_shorter_previous_month_uses_equal_days` and `test_dashboard_balance_scroll_keeps_anchor_cutoff_and_skips_shorter_months`. |
| UC30 / F30, F31 · usable incomplete check-ins get provisional comparisons | Confirmed | `test_dashboard_provisional_difference_and_warnings_are_localized` and `test_dashboard_tracking_gap_prevents_provisional_comparison`. |
| UC22 / F28–F31 · unallocated funds and funding shortfall | Confirmed | `test_savings_and_unallocated_funds_never_double_count_saved_plan` and `test_invalid_confirmed_snapshot_does_not_present_saved_savings_as_unallocated_cash`. |
| Cross-module Budget → Expense → Dashboard and Recommendations | Existing contracts | Full suite covers atomic schedule creation, payment after check-in, dashboard paid-bill removal, profile email changes, Recommendation completeness and auth/ownership. |
| Data migration and privacy | Build 4 implementation | SQLite fresh and previous schema, PostgreSQL SQL generation and [loopback PostgreSQL verification](automated/postgres-verification.log). Synthetic accounts only. |

The [case register](test-cases.csv) maps ER-01–ER-17 to exact test names. See the
[actual results](test-results.csv) and [verification summary](README.md).
