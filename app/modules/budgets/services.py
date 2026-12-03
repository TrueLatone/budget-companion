"""Authorized persistence for budget setup, generated/manual plans and confirmation."""

from contextlib import contextmanager
from datetime import timedelta
import hashlib
import json
from uuid import UUID

from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (
    AssignedExpenseTask, BudgetAllocation, BudgetExpense, BudgetMonth,
    BudgetPlan, ExpenseCategory,
)
from app.modules.budgets.rules import BudgetError, ExpenseInput, check_unit, generate_plans, money, validate_allocations
from app.modules.budgets.suggestions import SUGGESTED_EXPENSES


class BudgetNotFound(LookupError):
    """An identifier is invalid, absent or outside the authenticated owner."""


class BudgetConflict(BudgetError):
    """The current saved state cannot be changed by this operation."""


def _uuid(value):
    try:
        return value if isinstance(value, UUID) else UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        raise BudgetNotFound("Budget resource not found.") from None


def get_month(user_id, month_id, *, lock=False):
    statement = db.select(BudgetMonth).where(
        BudgetMonth.id == _uuid(month_id), BudgetMonth.user_id == _uuid(user_id),
    )
    if lock:
        statement = statement.with_for_update().execution_options(populate_existing=True)
    month = db.session.scalar(statement)
    if month is None:
        raise BudgetNotFound("Budget month not found.")
    return month


@contextmanager
def _write_month(user_id, month_id):
    # PostgreSQL uses the month row lock. SQLite ignores FOR UPDATE, so acquire
    # its write lock before reading the draft state (without changing the row).
    try:
        if db.session.get_bind().dialect.name == "sqlite":
            db.session.execute(db.update(BudgetMonth).where(
                BudgetMonth.id == _uuid(month_id), BudgetMonth.user_id == _uuid(user_id),
            ).values(available_vnd=BudgetMonth.available_vnd, updated_at=BudgetMonth.updated_at))
        month = get_month(user_id, month_id, lock=True)
        # Routes may have loaded plans before waiting for the lock. Refresh
        # those objects and their relationships before checking form snapshots.
        db.session.expire_all()
        yield month
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise BudgetConflict("The budget changed concurrently or violates a saved constraint. Reload and try again.") from exc
    except Exception:
        db.session.rollback()
        raise


def list_categories(user_id):
    return list(db.session.scalars(db.select(ExpenseCategory).where(
        db.or_(ExpenseCategory.user_id == _uuid(user_id), ExpenseCategory.user_id.is_(None)),
    ).order_by(ExpenseCategory.category_name, ExpenseCategory.id)))


def list_expenses(user_id, month_id):
    month = get_month(user_id, month_id)
    expenses = list(db.session.scalars(db.select(BudgetExpense).where(
        BudgetExpense.budget_month_id == month.id,
    ).order_by(BudgetExpense.expense_name, BudgetExpense.id)))
    _check_categories(month.user_id, expenses)
    return expenses


def list_plans(user_id, month_id):
    month = get_month(user_id, month_id)
    return list(db.session.scalars(db.select(BudgetPlan).where(
        BudgetPlan.budget_month_id == month.id,
    ).order_by(BudgetPlan.plan_type, BudgetPlan.id)))


def get_plan(user_id, month_id, plan_id):
    month = get_month(user_id, month_id)
    plan = db.session.scalar(db.select(BudgetPlan).where(
        BudgetPlan.id == _uuid(plan_id), BudgetPlan.budget_month_id == month.id,
    ))
    if plan is None:
        raise BudgetNotFound("Budget plan not found.")
    expenses = [allocation.budget_expense for allocation in plan.allocations]
    if any(expense is None or expense.budget_month_id != month.id for expense in expenses):
        raise BudgetError("The saved plan references an expense outside its month.")
    _check_categories(month.user_id, expenses)
    return plan


def get_confirmed_allocations(user_id, month_id):
    """Expense handoff: authorized monthly allocations, excluding all drafts.

    Amounts are monthly totals, not per-task amounts. This read-only function
    does not generate schedules or modify confirmed allocations.
    """
    month = get_month(user_id, month_id)
    plan_id = db.session.scalar(db.select(BudgetPlan.id).where(
        BudgetPlan.budget_month_id == month.id, BudgetPlan.status == "CONFIRMED",
    ))
    if plan_id is None:
        return []
    plan = get_plan(user_id, month.id, plan_id)
    return sorted(plan.allocations, key=lambda allocation: (allocation.budget_expense.expense_name, allocation.id))


def get_expense(user_id, month_id, expense_id):
    month = get_month(user_id, month_id)
    expense = db.session.scalar(db.select(BudgetExpense).where(
        BudgetExpense.id == _uuid(expense_id), BudgetExpense.budget_month_id == month.id,
    ))
    if expense is None:
        raise BudgetNotFound("Budget expense not found.")
    _check_categories(month.user_id, [expense])
    return expense


def _check_categories(user_id, expenses):
    for expense in expenses:
        if expense.category is None or expense.category.user_id not in (None, user_id):
            raise BudgetError("An expense references an unauthorized category.")


def _assert_editable(month):
    if db.session.scalar(db.select(BudgetPlan.id).where(
        BudgetPlan.budget_month_id == month.id, BudgetPlan.status == "CONFIRMED",
    )) is not None:
        raise BudgetConflict("This month's confirmed plan and expense setup are locked.")


def _discard_drafts(month):
    plans = list(db.session.scalars(db.select(BudgetPlan).where(
        BudgetPlan.budget_month_id == month.id, BudgetPlan.status == "GENERATED",
    )))
    for plan in plans:
        for allocation in plan.allocations:
            if db.session.scalar(db.select(AssignedExpenseTask.id).where(
                AssignedExpenseTask.allocation_id == allocation.id,
            ).limit(1)) is not None:
                raise BudgetConflict("A draft plan has scheduled tasks; it cannot be replaced.")
            db.session.delete(allocation)
    db.session.flush()
    for plan in plans:
        db.session.delete(plan)
    db.session.flush()


def _category(user_id, data):
    category_id = data.get("category_id")
    name = str(data.get("category_name") or "").strip()
    if category_id and name:
        raise BudgetError("Choose an existing category or enter a new category, not both.")
    if category_id:
        category = db.session.scalar(db.select(ExpenseCategory).where(
            ExpenseCategory.id == _uuid(category_id),
            db.or_(ExpenseCategory.user_id == user_id, ExpenseCategory.user_id.is_(None)),
        ))
        if category is None:
            raise BudgetNotFound("Category not found.")
        return category
    if not name or len(name) > 100:
        raise BudgetError("Enter a category name of 1 to 100 characters.")
    query = db.select(ExpenseCategory).where(
        ExpenseCategory.user_id == user_id,
        db.func.lower(db.func.trim(ExpenseCategory.category_name)) == name.lower(),
    )
    category = db.session.scalar(query)
    if category is None:
        category = ExpenseCategory(user_id=user_id, category_name=name)
        if user_id is None:
            # Catalog categories are shared across users and budget locks.
            try:
                with db.session.begin_nested():
                    db.session.add(category)
                    db.session.flush()
            except IntegrityError:
                category = db.session.scalar(query)
                if category is None:
                    raise
        else:
            db.session.add(category)
            db.session.flush()
    return category


def save_expense(user_id, month_id, data, *, expense_id=None):
    with _write_month(user_id, month_id) as month:
        expense = _save_expense(month, data, expense_id=expense_id)
    return expense


def _save_expense(month, data, *, expense_id=None, suggestion_key=None):
    """Shared validation/write path; caller owns the locked month transaction."""
    user_id = month.user_id
    _assert_editable(month)
    expense = get_expense(user_id, month.id, expense_id) if expense_id else None
    name = str(data.get("expense_name") or "").strip()
    priority = data.get("priority")
    frequency = data.get("allocation_frequency")
    if not name or len(name) > 120:
        raise BudgetError("Enter an expense name of 1 to 120 characters.")
    if priority not in {"P0", "P1", "P2"} or frequency not in {"DAILY", "WEEKLY", "MONTHLY"}:
        raise BudgetError("Choose a valid priority and allocation frequency.")
    for existing in list_expenses(user_id, month.id):
        if existing.id != (expense.id if expense else None) and existing.expense_name.casefold() == name.casefold():
            raise BudgetError("Expense names must be unique within the month.")
    estimate = money(data.get("estimated_amount"), "Estimated amount", optional=True)
    minimum = money(data.get("minimum_amount"), "Minimum amount", optional=True, positive=True)
    check_unit(estimate, month.planning_unit)
    check_unit(minimum, month.planning_unit)
    if minimum is not None and priority != "P1":
        raise BudgetError("Only P1 expenses may specify a minimum.")
    due_day = data.get("due_day")
    if due_day in (None, ""):
        due_day = None
    else:
        try:
            due_day = money(due_day, "Due day", positive=True)
        except BudgetError:
            raise BudgetError("Due day must be an integer from 1 to 31.") from None
        if due_day > 31 or frequency != "MONTHLY":
            raise BudgetError("Due day must be 1 to 31 and only applies to monthly expenses.")
    recurring = data.get("is_recurring", False)
    if type(recurring) is not bool:
        raise BudgetError("Recurring must be a boolean.")
    category = _category(month.user_id, data)
    _discard_drafts(month)
    if expense is None:
        expense = BudgetExpense(budget_month_id=month.id, suggestion_key=suggestion_key)
        db.session.add(expense)
    elif expense.expense_name != name:
        expense.suggestion_key = None
    expense.expense_name = name
    expense.category_id = category.id
    expense.priority = priority
    expense.estimated_amount = estimate
    expense.minimum_amount = minimum
    expense.allocation_frequency = frequency
    expense.is_recurring = recurring
    expense.due_day = due_day
    return expense


def delete_expense(user_id, month_id, expense_id):
    with _write_month(user_id, month_id) as month:
        _assert_editable(month)
        expense = get_expense(user_id, month.id, expense_id)
        _discard_drafts(month)
        db.session.delete(expense)


def previous_confirmed_month(month):
    if month.month_start.year == 1 and month.month_start.month == 1:
        return None
    previous = (month.month_start - timedelta(days=1)).replace(day=1)
    return db.session.scalar(db.select(BudgetMonth).where(
        BudgetMonth.user_id == month.user_id,
        BudgetMonth.month_start == previous,
        BudgetMonth.plans.any(BudgetPlan.status == "CONFIRMED"),
    ))


def reuse_previous_setup(user_id, month_id, source_id, mode):
    if mode not in ("all", "recurring"):
        raise BudgetError("Choose which expenses to reuse.")
    with _write_month(user_id, month_id) as month:
        _assert_editable(month)
        if month.budget_expenses or month.plans:
            raise BudgetConflict("Reuse is available only before adding expenses.")
        source = previous_confirmed_month(month)
        if source is None or str(source.id) != str(source_id):
            raise BudgetConflict("The previous confirmed month is unavailable.")
        get_month(user_id, source.id, lock=True)
        rows = list_expenses(user_id, source.id)
        if mode == "recurring":
            rows = [row for row in rows if row.is_recurring]
        if not rows:
            raise BudgetError("No expenses are marked to repeat.")
        # Preserve exact setup values, even from a legacy single-VND month.
        # The user can revise them before the new month's unit checks at generation.
        for row in rows:
            db.session.add(BudgetExpense(
                budget_month_id=month.id, category_id=row.category_id, expense_name=row.expense_name,
                priority=row.priority, estimated_amount=row.estimated_amount,
                minimum_amount=row.minimum_amount, allocation_frequency=row.allocation_frequency,
                due_day=row.due_day, is_recurring=row.is_recurring, suggestion_key=row.suggestion_key,
            ))
        month.setup_reuse_mode = mode
        needs_unit_review = any(amount is not None and amount % month.planning_unit
                                for row in rows for amount in (row.minimum_amount, row.estimated_amount))
        return len(rows), needs_unit_review


def apply_suggested_expenses(user_id, month_id, selected_keys, values=None):
    """Atomically add selected hints through the normal Budget write path.

    Idempotency is semantic: an existing case-insensitive expense name in this
    month always wins, including user edits and explicit zero/unknown values.
    No submitted amount, priority or identity can overwrite an existing row.
    """
    with _write_month(user_id, month_id) as month:
        _assert_editable(month)
        return _add_suggestions(month, selected_keys, values)


def _add_suggestions(month, selected_keys, values):
    user_id = month.user_id
    known = {item.key: item for item in SUGGESTED_EXPENSES}
    if (not isinstance(selected_keys, (list, tuple)) or not selected_keys
            or any(not isinstance(key, str) or key not in known for key in selected_keys)
            or len(set(selected_keys)) != len(selected_keys)):
        raise BudgetError("Select at least one valid suggested expense, once each.")
    if values is not None and not isinstance(values, dict):
        raise BudgetError("Invalid suggested expense values.")
    values = values or {}
    existing = {e.expense_name.strip().casefold() for e in list_expenses(user_id, month.id)}
    category_names = {known[key].category for key in selected_keys if known[key].name.casefold() not in existing}
    # Acquire shared category identities in the same order for concurrent setups.
    categories = {name: _category(None, {"category_name": name}) for name in sorted(category_names)}
    created = []
    for key in selected_keys:
        suggestion = known[key]
        if suggestion.name.casefold() in existing:
            continue
        fields = values.get(key, {})
        if not isinstance(fields, dict):
            raise BudgetError("Invalid suggested expense fields.")
        created.append(_save_expense(month, {
            "expense_name": suggestion.name, "priority": suggestion.priority,
            "category_id": categories[suggestion.category].id,
            "estimated_amount": fields.get("estimated_amount"),
            "minimum_amount": fields.get("minimum_amount"),
            "allocation_frequency": fields.get("allocation_frequency", suggestion.frequency),
            "due_day": fields.get("due_day"),
            "is_recurring": fields.get("is_recurring", False),
        }, suggestion_key=key))
        existing.add(suggestion.name.casefold())
    return created


def plan_breakdown(user_id, month_id, plan_id):
    """Compute display totals from saved allocations, never mutable month funds."""
    plan = get_plan(user_id, month_id, plan_id)
    totals = {"P0": 0, "P1": 0, "P2": 0, "Savings": plan.planned_savings}
    for allocation in plan.allocations:
        totals[allocation.budget_expense.priority] += allocation.allocated_amount
    return totals


def _inputs(user_id, month_id):
    expenses = list_expenses(user_id, month_id)
    return [ExpenseInput(e.id, e.expense_name, e.priority, e.estimated_amount, e.minimum_amount) for e in expenses]


def generate_budget_plans(user_id, month_id, *, selected=(), values=None, custom=None, savings_target=None):
    with _write_month(user_id, month_id) as month:
        _assert_editable(month)
        if selected:
            _add_suggestions(month, selected, values)
        if custom:
            _save_expense(month, custom)
        if savings_target is not None:
            month.savings_target = money(savings_target, "Savings target", optional=True)
        proposals = generate_plans(month.available_vnd, _inputs(user_id, month.id), month.planning_unit,
                                   savings_target=month.savings_target)
        _discard_drafts(month)
        plans = []
        for proposal in proposals:
            plan = BudgetPlan(
                budget_month_id=month.id, plan_type=proposal["plan_type"],
                planned_savings=proposal["planned_savings"], status="GENERATED",
            )
            db.session.add(plan)
            db.session.flush()
            for expense_id, amount in proposal["allocations"]:
                db.session.add(BudgetAllocation(
                    plan_id=plan.id, budget_expense_id=expense_id, allocated_amount=amount,
                ))
            plans.append(plan)
    return plans


def plan_draft_fingerprint(plan):
    """Stable, non-secret version token for an editable saved plan.

    KAN-19 does not need a version column. This hashes one saved plan's
    allocation content; ``customization_fingerprint`` combines the selected
    source, current MANUAL draft, and monthly funds for a safe form token.
    """
    content = {
        "id": str(plan.id),
        "status": plan.status,
        "type": plan.plan_type,
        "savings": plan.planned_savings,
        "allocations": sorted(
            [(str(a.budget_expense_id), a.allocated_amount) for a in plan.allocations],
            key=lambda part: part[0],
        ),
    }
    payload = json.dumps(content, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def customization_fingerprint(user_id, month_id, source_plan_id):
    """Optimistic lock token for the *whole* editable manual-plan workflow.

    A generated source plan stays unchanged when a MANUAL draft is saved.
    Consequently fingerprinting the source alone cannot detect two browser tabs
    overwriting the same MANUAL draft. Include the latest MANUAL candidate,
    current available funds and source before accepting a save.

    The caller must check this value again inside ``_write_month``. Tokens are
    not authentication credentials: month ownership/CSRF are verified separately.
    """
    month = get_month(user_id, month_id)
    source = get_plan(user_id, month.id, source_plan_id)
    manual_plans = list(db.session.scalars(db.select(BudgetPlan).where(
        BudgetPlan.budget_month_id == month.id,
        BudgetPlan.plan_type == "MANUAL", BudgetPlan.status == "GENERATED",
    )))
    if len(manual_plans) > 1:
        raise BudgetConflict("Multiple manual drafts exist. Resolve the duplicate before saving.")
    payload = {
        "month": str(month.id),
        "funds": month.available_vnd,
        "source": plan_draft_fingerprint(source),
        "manual": plan_draft_fingerprint(manual_plans[0]) if manual_plans else None,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def save_manual_plan(user_id, month_id, source_plan_id, editable_amounts, *, expected_fingerprint):
    """Save a separate MANUAL candidate; keep all three generated strategies.

    The caller supplies exactly one P1/P2 amount per included expense; P0 is
    taken solely from the saved source plan. Existing KAN-19 allocations and
    confirmation rules remain authoritative. No scheduled/confirmed data edits.
    """
    if not isinstance(editable_amounts, dict):
        raise BudgetError("Invalid allocation changes.")
    with _write_month(user_id, month_id) as month:
        _assert_editable(month)
        source = get_plan(user_id, month.id, source_plan_id)
        if source.status != "GENERATED" or source.plan_type not in {"SAVING", "BALANCED", "LIFESTYLE", "MANUAL"}:
            raise BudgetConflict("Only a generated budget option can be customized.")
        # Require the token on *every* write; an omitted hidden field must not
        # bypass concurrency protection. Recheck under the owned-month lock.
        if (not isinstance(expected_fingerprint, str) or
                len(expected_fingerprint) != 64 or
                customization_fingerprint(user_id, month.id, source.id) != expected_fingerprint):
            raise BudgetConflict("The plan was changed in another tab. Reload before customizing.")
        inputs = _inputs(user_id, month.id)
        original = list(source.allocations)
        validate_allocations(month.available_vnd, inputs,
                             [(a.budget_expense_id, a.allocated_amount) for a in original],
                             source.planned_savings)
        if any(a.tasks for a in original):
            raise BudgetConflict("A scheduled plan cannot be customized.")
        editable = {str(a.budget_expense_id) for a in original
                    if a.budget_expense.priority in ("P1", "P2")}
        if set(editable_amounts) != editable:
            raise BudgetError("Submit exactly one amount for each P1 and P2 expense.")
        values = {str(key): money(value, "Allocation", positive=True)
                  for key, value in editable_amounts.items()}
        for amount in values.values():
            check_unit(amount, month.planning_unit)
        allocations = [(a.budget_expense_id,
                        a.allocated_amount if a.budget_expense.priority == "P0"
                        else values[str(a.budget_expense_id)]) for a in original]
        saved_savings = month.available_vnd - sum(amount for _, amount in allocations)
        if saved_savings < 0:
            raise BudgetError("Allocations exceed available funds.")
        _check_savings_target(month, saved_savings)
        validate_allocations(month.available_vnd, inputs, allocations, saved_savings)

        manual_candidates = list(db.session.scalars(db.select(BudgetPlan).where(
            BudgetPlan.budget_month_id == month.id, BudgetPlan.plan_type == "MANUAL",
            BudgetPlan.status == "GENERATED",
        )))
        if len(manual_candidates) > 1:
            raise BudgetConflict("Multiple manual drafts exist. Resolve the duplicate before saving.")
        manual = manual_candidates[0] if manual_candidates else None
        if manual is None:
            manual = BudgetPlan(budget_month_id=month.id, plan_type="MANUAL",
                                status="GENERATED", planned_savings=saved_savings)
            db.session.add(manual)
            db.session.flush()
        else:
            if any(a.tasks for a in manual.allocations):
                raise BudgetConflict("A scheduled customized plan cannot be overwritten.")
            manual.planned_savings = saved_savings
        by_expense = {item.budget_expense_id: item for item in manual.allocations}
        if len(by_expense) != len(manual.allocations):
            raise BudgetError("Stored customized allocations are inconsistent.")
        expected = {exp_id for exp_id, _ in allocations}
        if set(by_expense) - expected:
            raise BudgetConflict("Customized plan contains outdated expenses. Regenerate plans.")
        for expense_id, amount in allocations:
            if expense_id in by_expense:
                by_expense[expense_id].allocated_amount = amount
            else:
                db.session.add(BudgetAllocation(
                    plan_id=manual.id, budget_expense_id=expense_id, allocated_amount=amount,
                ))
        db.session.flush()
    return manual


def confirm_plan(user_id, month_id, plan_id, *, expected_fingerprint=None):
    with _write_month(user_id, month_id) as month:
        return _confirm_locked(user_id, month, plan_id, expected_fingerprint)


def confirm_and_schedule(user_id, month_id, plan_id, expected_fingerprint=None):
    from app.modules.expenses.services import schedule_locked_month
    from app.modules.expenses.validators import ValidationError

    with _write_month(user_id, month_id) as month:
        plan = _confirm_locked(user_id, month, plan_id, expected_fingerprint)
        db.session.flush()
        try:
            schedule_locked_month(month)
        except ValidationError as error:
            raise BudgetConflict(str(error)) from error
        return plan


def _check_savings_target(month, savings):
    if month.savings_target is not None and savings < month.savings_target:
        raise BudgetError("Planned savings must meet the monthly savings target.")


def _confirm_locked(user_id, month, plan_id, expected_fingerprint):
    plan = get_plan(user_id, month.id, plan_id)
    if plan.status == "CONFIRMED":
        return plan  # A retry never rewrites the original confirmed snapshot.
    _assert_editable(month)
    if plan.status != "GENERATED":
        raise BudgetConflict("Only a generated plan can be confirmed.")
    # A MANUAL draft can be edited in a second tab while its confirmation
    # page stays open. The route requires a token only for MANUAL plans;
    # generated-strategy confirmation retains its existing API contract.
    if (plan.plan_type == "MANUAL" and expected_fingerprint is not None and
            plan_draft_fingerprint(plan) != expected_fingerprint):
        raise BudgetConflict("The manual plan changed in another tab. Review the latest amounts before confirming.")
    validate_allocations(
        month.available_vnd, _inputs(user_id, month.id),
        [(a.budget_expense_id, a.allocated_amount) for a in plan.allocations],
        plan.planned_savings,
    )
    _check_savings_target(month, plan.planned_savings)
    if any(a.tasks for a in plan.allocations):
        raise BudgetConflict("Tasks must be scheduled after confirmation.")
    plan.status = "CONFIRMED"
    return plan
