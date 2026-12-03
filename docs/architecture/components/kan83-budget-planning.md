# Build 4 Budget Planning

KAN-83 adds previous-month expense reuse (UC28) and an optional savings target (UC29). The confirmed Budget page exposes the original schedule (UC12) alongside the Expense Planning handoff.

## Reuse expense setup

On an empty, editable budget month, choose **Copy all expenses** or **Use recurring expenses only**. The source is the immediately preceding calendar month for the signed-in user, and it must have a confirmed plan. The destination receives editable expense settings, including category, priority, estimates, minimums, frequency, due day, and recurring flag. Each month retains its own funds, savings target, allocations, tasks, and expense records. If a copied amount from a legacy month needs to be adjusted to the destination's planning unit, the app shows a review message.

## Monthly savings target

Set an optional target before generating Saving, Balanced, and Lifestyle. The maximum is the available funds less all protected amounts. P0 receives its exact estimate, P1 keeps its minimum or one planning unit, and included P2 expenses keep one planning unit each. To reach the target, generation first reduces the P2 surplus, then the P1 surplus. An infeasible target displays the maximum. Customization and confirmation enforce the target and keep allocations plus planned savings equal to available funds.

New months use a 1,000 VND planning unit. Existing legacy months can retain the one-VND unit. Migration `19a01e000004` adds nullable `savings_target` and `setup_reuse_mode` fields to `budget_months`.

## Confirmation and schedules

**Confirm saved plan** creates the schedule in the same transaction and opens Expense Planning. Repeating confirmation preserves the assigned task IDs. On the confirmed Budget page, **View original schedule** opens the read-only Day, Week, and Month views. These show each task's `original_limit`. The Expense Planning calendar shows `current_limit` for tracking and check-in.

See the [HTML route contracts](../api-contracts.md#verified-build-4-budget-planning-contract) and [Build 4 verification](../../build4-verification.md).
