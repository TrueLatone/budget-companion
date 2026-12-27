from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from app.modules.budgets import services as plans
from app.modules.expenses import services as expenses


@pytest.fixture
def editable(store, month):
    store.get_bind.return_value.dialect.name = "sqlite"
    store.scalar.return_value = month
    store.scalar.side_effect = [month, None, month, None]
    return dict(expense_name="Coffee", allocation_frequency="MONTHLY",
                category_name="Food", priority="P1", due_day=31)


@pytest.mark.parametrize("changes", [
    {"expense_name": "  "}, {"priority": "P3"}, {"allocation_frequency": "DAILY"},
    {"priority": "P0", "minimum_amount": 1000}, {"due_day": 32}, {"due_day": 0},
    {"is_recurring": 1}, {"category_name": ""}, {"category_id": "bad"}, {"estimated_amount": 999},
])
def test_bad_expense_rolls_back(editable, store, month, changes):
    with pytest.raises(plans.BudgetError):
        plans.save_expense(month.user_id, month.id, editable | changes)
    store.rollback.assert_called_once()
    store.commit.assert_not_called()


def test_save_and_conflict(editable, store, month):
    saved = plans.save_expense(month.user_id, month.id, editable)
    assert saved.expense_name == "Coffee" and saved.due_day == 31
    store.commit.assert_called_once()
    store.scalar.side_effect = [month, None, month, None]
    store.commit.side_effect = IntegrityError(None, None, Exception())
    with pytest.raises(plans.BudgetConflict):
        plans.save_expense(month.user_id, month.id, editable)
    store.rollback.assert_called_once()


def test_ownership_and_plan_handoff(store, month, allocations):
    uid, mid = month.user_id, month.id
    plan = allocations[0].plan
    store.scalar.side_effect = [month, plan.id, month, plan, month, plan, month, None]
    rows = plans.get_confirmed_allocations(uid, mid)
    assert [r.budget_expense.expense_name for r in rows] == ["Electricity", "Food", "Games", "Rent", "Water"]
    assert plans.plan_breakdown(uid, mid, plan.id) == dict(P0=300000, P1=200000, P2=100000, Savings=400000)
    assert plans.get_confirmed_allocations(uid, mid) == []
    with pytest.raises(plans.BudgetNotFound):
        plans.get_month(uid, "bad")
    allocations[0].budget_expense.category.user_id = uuid4()
    store.scalar.side_effect = [month, allocations[0].budget_expense]
    with pytest.raises(plans.BudgetError, match="unauthorized"):
        plans.get_expense(uid, mid, allocations[0].budget_expense_id)
    store.commit.assert_not_called()


def test_generate_replaces_only_drafts(month, allocations, store):
    store.scalar.side_effect = [month, None, month, None] + [None] * 5
    store.scalars.side_effect = [[a.budget_expense for a in allocations], [allocations[0].plan]]
    allocations[0].plan.status = "GENERATED"
    result = plans.generate_budget_plans(month.user_id, month.id, savings_target=100000)
    assert {p.plan_type for p in result} == {"BALANCED", "LIFESTYLE", "SAVING"}
    assert all(p.status == "GENERATED" and p.planned_savings >= 100000 for p in result)
    assert store.delete.call_count == 6
    assert store.add.call_count == 18


@pytest.mark.parametrize("mode", ["manual", "stale", "over", "missing", "confirm", "retry"])
def test_plan_changes(month, allocations, store, stub, mode):
    uid, mid = month.user_id, month.id
    source = allocations[0].plan
    source.status = "CONFIRMED" if mode == "retry" else "GENERATED"
    stub(plans, "get_month", month)
    stub(plans, "get_plan", source)
    stub(plans, "list_expenses", [a.budget_expense for a in allocations])
    store.scalar.return_value = None
    if mode in ("confirm", "retry"):
        assert plans.confirm_plan(uid, mid, source.id).status == "CONFIRMED"
        assert store.scalar.called == (mode == "confirm")
        return
    token = plans.customization_fingerprint(uid, mid, source.id)
    amounts = {str(a.budget_expense_id): 150000 for a in allocations[3:]}
    if mode == "stale":
        month.available_vnd += 1000
    if mode == "over":
        amounts[str(allocations[-1].budget_expense_id)] = 1000000
    if mode == "missing":
        amounts.clear()
    if mode == "manual":
        result = plans.save_manual_plan(uid, mid, source.id, amounts, expected_fingerprint=token)
        assert (result.plan_type, result.planned_savings) == ("MANUAL", 400000)
        assert [c.args[0].allocated_amount for c in store.add.call_args_list[1:]] == [100000] * 3 + [150000] * 2
        assert allocations[-1].allocated_amount == 100000
    else:
        with pytest.raises(plans.BudgetConflict if mode == "stale" else plans.BudgetError):
            plans.save_manual_plan(uid, mid, source.id, amounts, expected_fingerprint=token)
        store.rollback.assert_called_once()


def test_reuse_recurring_only(store, month, allocations, stub):
    prior = allocations[0].plan.budget_month
    target = plans.BudgetMonth(id=uuid4(), user_id=month.user_id, planning_unit=1000,
                               month_start=month.month_start.replace(month=5))
    store.scalar.side_effect = [target, None, prior, prior]
    rows = [a.budget_expense for a in allocations]
    rows[0].is_recurring = True
    stub(plans, "list_expenses", rows)
    assert plans.reuse_previous_setup(month.user_id, target.id, prior.id, "recurring") == (1, False)
    assert store.add.call_args.args[0].expense_name == "Rent"


def test_suggest_once(store, month, stub):
    store.scalar.side_effect = [month, None]
    suggestion = plans.SUGGESTED_EXPENSES[0]
    stub(plans, "list_expenses", [])
    stub(plans, "_category", plans.ExpenseCategory(id=uuid4()))
    save = stub(plans, "_save_expense", "new")
    assert plans.apply_suggested_expenses(month.user_id, month.id, [suggestion.key]) == ["new"]
    assert save.call_args.args[1]["expense_name"] == suggestion.name
    with pytest.raises(plans.BudgetError):
        plans._add_suggestions(month, [suggestion.key] * 2, None)
