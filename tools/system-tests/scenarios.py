"""Seed only the data required to start the PA5 system scenarios."""

import secrets
from datetime import date
from uuid import uuid4

from flask import abort, jsonify, request
from werkzeug.security import generate_password_hash

from app.extensions import csrf, db
from app.models import User, UserPreference
from app.modules.budget_periods.services import create_budget_month
from app.modules.budgets import services as budgets
from app.modules.expenses import services as expenses
from test_sprint4_budget_planning import D1_EXPENSES, _entry


def install_fixture(app, token, today):
    password = secrets.token_urlsafe(24)
    password_hash = generate_password_hash(password)

    @app.post("/__test__/pa5")
    @csrf.exempt
    def scenario():
        if request.remote_addr != "127.0.0.1" or request.headers.get("X-PA5-Token") != token:
            abort(404)
        profile = request.json.get("profile", "empty")
        if profile not in {"empty", "months", "setup", "draft", "spending", "comparison", "reminders",
                           "shortfall", "alerts", "muted"}:
            abort(400)

        owner = User(email=f"pa5-{uuid4().hex}@example.com", password_hash=password_hash)
        db.session.add(owner)
        db.session.commit()
        result = {"email": owner.email, "password": password, "today": today.isoformat()}
        if profile == "empty":
            return jsonify(result)

        month = create_budget_month(owner.id, "2026-07", 7_000_000)
        future = create_budget_month(owner.id, "2026-08", 6_000_000)
        result.update(month=str(month.id), future=str(future.id))
        if profile == "months":
            return jsonify(result)

        for row in D1_EXPENSES:
            name, priority, estimate, minimum, frequency, due = row
            if name in {"Rent", "Electricity", "Water"}:
                due = {"Rent": 30, "Electricity": 31, "Water": 29}[name]
            entry = _entry((name, priority, estimate, minimum, frequency, due))
            entry["is_recurring"] = name in {"Rent", "Food"}
            budgets.save_expense(owner.id, month.id, entry)
        result["items"] = {item.expense_name: str(item.id) for item in budgets.list_expenses(owner.id, month.id)}
        if profile == "setup":
            return jsonify(result)

        plans = budgets.generate_budget_plans(owner.id, month.id)
        result["plans"] = {p.plan_type: str(p.id) for p in plans}
        if profile == "draft":
            return jsonify(result)

        budgets.confirm_and_schedule(owner.id, month.id, result["plans"]["BALANCED"])
        tasks = expenses.ensure_tasks_for_month(owner.id, month.id)
        result["rent"] = str(next(task.id for task in tasks if task.allocation.budget_expense.expense_name == "Rent"))
        result["tasks"] = {
            task.allocation.budget_expense.expense_name: str(task.id) for task in tasks
            if task.allocation.budget_expense.expense_name in {"Rent", "Electricity", "Water"}
        }
        if profile in {"alerts", "muted"}:
            limit = sum(a.allocated_amount for a in budgets.get_confirmed_allocations(owner.id, month.id))
            expenses.checkin_task(owner.id, result["rent"], action="actual",
                                  amount_raw="100000", expense_date_raw=today.isoformat(),
                                  idempotency_key=uuid4().hex)
            purchase = record(owner.id, month.id, "Train", "Transit", limit - 100_000, today)
            if profile == "muted":
                db.session.add(UserPreference(user_id=owner.id, budget_alerts_enabled=False))
                db.session.commit()
            return jsonify(dict(result, limit=limit, record=str(purchase.id)))
        if profile == "shortfall":
            month.available_vnd = 1_000_000
            db.session.commit()
        if profile != "reminders":
            one = record(owner.id, month.id, "July train ticket", "Train", 160_000, date(2026, 7, 30))
            two = record(owner.id, month.id, "July grocery receipt", "Food", 40_000, date(2026, 7, 29))
            result.update(record=str(one.id), second=str(two.id))
        if profile == "comparison":
            for task in tasks:
                valid_day = task.assigned_date <= today
                if valid_day and str(task.id) != result["rent"]:
                    expenses.checkin_task(owner.id, task.id, action="no_expense")
            for year_month, amount in (("2026-01", 180_000), ("2026-02", 220_000), ("2026-06", 300_000)):
                previous = create_budget_month(owner.id, year_month, 1_000_000)
                for name in ("Rent", "Electricity", "Water"):
                    budgets.save_expense(owner.id, previous.id, {
                        "expense_name": name, "category_name": name, "priority": "P0",
                        "estimated_amount": 100_000, "allocation_frequency": "MONTHLY", "due_day": 30,
                    })
                prior_plan = budgets.generate_budget_plans(owner.id, previous.id)[0]
                budgets.confirm_and_schedule(owner.id, previous.id, prior_plan.id)
                for task in expenses.ensure_tasks_for_month(owner.id, previous.id):
                    expenses.checkin_task(owner.id, task.id, action="no_expense")
                record(owner.id, previous.id, "Previous purchase", "Archive", amount, date.fromisoformat(year_month + ("-28" if year_month.endswith("-02") else "-30")))
                if year_month.endswith("-06"):
                    result["previous"] = str(previous.id)
        return jsonify(result)


def record(owner, month, title, category, amount, day):
    return expenses.create_unexpected_record(owner, {
        "budget_month_id": str(month), "title": title, "category": category,
        "priority": "P2", "expense_date": day.isoformat(), "amount": str(amount),
        "idempotency_key": uuid4().hex,
    })
