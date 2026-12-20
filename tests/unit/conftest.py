from datetime import date
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from app import create_app
from app.extensions import db
from app.models import BudgetMonth, User


@pytest.fixture
def web():
    return create_app(dict(TESTING=True, SECRET_KEY="unit-only",
                           SQLALCHEMY_DATABASE_URI="sqlite://", WTF_CSRF_ENABLED=False))


@pytest.fixture
def store(monkeypatch):
    session = MagicMock(name="session")
    monkeypatch.setattr(db, "session", session)
    return session


@pytest.fixture
def owner():
    return User(id=uuid4(), email="owner@example.org", is_active=True)


@pytest.fixture
def month(owner):
    return BudgetMonth(id=uuid4(), user_id=owner.id, month_start=date(2026, 4, 1),
                       tracking_start_date=date(2026, 4, 1), available_vnd=1000000, planning_unit=1000)


@pytest.fixture
def allocations(month):
    from app.models import BudgetAllocation, BudgetExpense, BudgetPlan, ExpenseCategory
    plan = BudgetPlan(id=uuid4(), budget_month_id=month.id, budget_month=month,
                      planned_savings=400000, plan_type="BALANCED", status="CONFIRMED")
    for name, priority in zip(("Rent", "Electricity", "Water", "Food", "Games"),
                              ("P0", "P0", "P0", "P1", "P2")):
        category = ExpenseCategory(id=uuid4(), category_name=name, user_id=month.user_id)
        expense = BudgetExpense(id=uuid4(), budget_month_id=month.id, expense_name=name,
                                priority=priority, estimated_amount=100000, category=category,
                                category_id=category.id, allocation_frequency="MONTHLY",
                                minimum_amount=50000 if priority == "P1" else None)
        BudgetAllocation(id=uuid4(), plan=plan, plan_id=plan.id, budget_expense=expense,
                         budget_expense_id=expense.id, allocated_amount=200000 if priority == "P1" else 100000)
    return list(plan.allocations)


@pytest.fixture
def stub(monkeypatch):
    def install(module, name, value):
        fake = MagicMock(return_value=value)
        monkeypatch.setattr(module, name, fake)
        return fake
    return install



@pytest.fixture
def ledger(allocations, month):
    """April. Five monthly limits, two purchases per category and 30 inclusive days."""
    from app.models import AssignedExpenseTask, ExpenseRecord
    from types import SimpleNamespace

    tasks, records = [], []
    for allocation in allocations:
        expense = allocation.budget_expense
        task = AssignedExpenseTask(id=uuid4(), allocation=allocation, allocation_id=allocation.id,
                                   assigned_date=month.month_start, period_end=date(2026, 4, 30),
                                   original_limit=allocation.allocated_amount,
                                   current_limit=allocation.allocated_amount, task_status="RECORDED")
        tasks.append(task)
        for day in (1, 30):
            records.append(ExpenseRecord(
                id=uuid4(), task_id=task.id, task=task, budget_month_id=month.id,
                record_type="PLANNED", expense_date=date(2026, 4, day),
                category=expense.category, category_id=expense.category_id,
                amount=allocation.allocated_amount // 2,
            ))
    return SimpleNamespace(tasks=tasks, records=records)
