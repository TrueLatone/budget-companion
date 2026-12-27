"""Disposable Cypress harness. Never registered by the production application."""
from datetime import date, datetime
import calendar
import hashlib
import json
import os
from pathlib import Path
import threading
from types import SimpleNamespace
from uuid import uuid4


def create_server(directory: Path, cov, token):
    os.environ["PYTHON_DOTENV_DISABLED"] = "1"

    from flask import abort, jsonify, request
    from werkzeug.security import generate_password_hash
    from werkzeug.serving import make_server
    from app import create_app
    from tools.database_safety import guard_sqlite_test_engine
    from app.extensions import db, csrf
    from app.models import (
        User, BudgetMonth, BudgetExpense, BudgetPlan, BudgetAllocation,
        AssignedExpenseTask, ExpenseRecord, BudgetAdjustment, BudgetAdjustmentDetail,
    )
    from app.modules.budget_periods.services import create_budget_month
    from app.modules.budgets import services as budgets
    from app.modules.expenses import services as expenses, presentation
    from app.modules.recommendations import services

    database = directory / ("browser-" + uuid4().hex + ".sqlite")
    app = create_app(dict(TESTING=True, SECRET_KEY="disposable-cypress-only",
        SQLALCHEMY_DATABASE_URI="sqlite:///" + database.as_posix(),
        SESSION_COOKIE_SECURE=False, WTF_CSRF_ENABLED=True))
    state = {"today": date(2026, 11, 3), "invalid": 0, "month": None}
    services.today_vn = expenses.today_vn = lambda: state["today"]
    presentation.now_utc = lambda: datetime.combine(state["today"], datetime.min.time()).replace(hour=12)
    original_load = services._load

    def load_with_boundary_records(*args, **kwargs):
        data = original_load(*args, **kwargs)
        # The canonical DB rejects malformed amounts. Inject only at the
        # Recommendation boundary, explicitly distinguished in evidence.
        if state["invalid"] and data.records:
            reference = data.records[0]
            data.records.extend(SimpleNamespace(
                id=record_id, amount=None, category_id=reference.category_id,
                category=reference.category, priority="P1", expense_date=data.month.month_start,
                record_type="PLANNED", task_id=None, title="Malformed boundary fixture",
            ) for record_id in state["invalid_ids"])
        return data

    services._load = load_with_boundary_records
    with app.app_context():
        guard_sqlite_test_engine(db.engine, database)
        db.create_all()

    def protect():
        if request.remote_addr not in {"127.0.0.1", "::1"} or request.headers.get("X-Rec-Test-Token") != token:
            abort(404)
        cov.switch_context("fixture")

    def snapshot():
        payload = {}
        for model in (BudgetMonth, BudgetExpense, BudgetPlan, BudgetAllocation,
                      AssignedExpenseTask, ExpenseRecord, BudgetAdjustment, BudgetAdjustmentDetail):
            payload[model.__tablename__] = [
                list(row) for row in db.session.execute(db.select(*model.__table__.columns).order_by(model.id))]
        digest = hashlib.sha256(json.dumps(payload, default=str, sort_keys=True).encode()).hexdigest()
        return {"digest": digest, "counts": {name: len(rows) for name, rows in payload.items()}}

    def history(owner, key, kind):
        previous = create_budget_month(owner.id, key, 2_000_000, planning_unit=1)
        for name in ("Rent", "Electricity", "Water"):
            budgets.save_expense(owner.id, previous.id, dict(
                expense_name=name, category_name=name, priority="P0",
                estimated_amount=100_000, allocation_frequency="MONTHLY"))
        plan = budgets.generate_budget_plans(owner.id, previous.id)[1]
        budgets.confirm_plan(owner.id, previous.id, plan.id)
        tasks = expenses.ensure_tasks_for_month(owner.id, previous.id)
        if kind != "missing":
            for task in tasks:
                expenses.checkin_task(owner.id, task.id, action="no_expense")
        if kind == "complete":
            for i in range(10):
                expenses.checkin_task(owner.id, tasks[i % 3].id, action="actual",
                    amount_raw="31000", expense_date_raw=key + ("-30" if i == 9 else "-01"),
                    idempotency_key=uuid4().hex)

    @app.post("/__test__/scenario")
    @csrf.exempt
    def scenario():
        protect()
        try:
            options = request.get_json()
            mode = options.get("mode", "complete")
            state["today"] = date(2026, 11, 15) if mode == "open" else (
                date(2026, 3, 3) if mode == "february" else
                date(2026, 10, 31) if mode == "last_day" else date(2026, 11, 3))
            month_value = ("2026-11" if mode == "open" else "2026-12" if mode == "future"
                else "2026-02" if mode == "february" else "2026-10")
            state["invalid"] = int(options.get("invalid", 0))
            state["invalid_ids"] = [uuid4() for _ in range(state["invalid"])]
            db.session.remove()
            db.drop_all()
            db.create_all()
            owner = User(email="recommendation-cypress@example.com",
                password_hash=generate_password_hash("test-password"))
            db.session.add(owner)
            db.session.commit()
            month = create_budget_month(owner.id, month_value,
                600_000 if options.get("no_savings") else 5_000_000, planning_unit=1)
            state["month"] = month.id
            for index in range(3):
                budgets.save_expense(owner.id, month.id, dict(
                    expense_name=f"Recommendation {index}", category_name=f"Category {index}",
                    priority="P1", estimated_amount=100_000, allocation_frequency="MONTHLY",
                    minimum_amount=100_000 if options.get("no_savings") else None))
            for index, name in enumerate(["Rent", "Electricity", "Water"]):
                budgets.save_expense(owner.id, month.id, dict(
                    expense_name=name, category_name=f"Category {index}", priority="P0",
                    estimated_amount=100_000, allocation_frequency="MONTHLY"))
            if mode != "no_plan":
                plan = budgets.generate_budget_plans(owner.id, month.id)[1]
                budgets.confirm_plan(owner.id, month.id, plan.id)
                tasks = expenses.ensure_tasks_for_month(owner.id, month.id)
                for task in tasks:
                    task.current_limit = 100_000
                db.session.commit()
                for task in tasks:
                    if task.assigned_date <= state["today"]:
                        expenses.checkin_task(owner.id, task.id, action="no_expense")
                count = int(options.get("count", 10))
                if mode in {"empty", "missing", "future"}:
                    count = 0
                if count:
                    category_count = int(options.get("categories", 3))
                    eligible = sorted((t for t in tasks if int(t.allocation.budget_expense.category.category_name[-1]) < category_count),
                        key=lambda t: t.allocation.budget_expense.expense_name)
                    target_name = "Rent" if options.get("target_priority") == "P0" else "Recommendation 0"
                    target = next(t for t in eligible if t.allocation.budget_expense.expense_name == target_name)
                    others = [t for t in eligible if t.id != target.id]
                    target_count = count - len(others)
                    target_total = int(options.get("amount", 110_000))
                    purchase_tasks = others + [target] * target_count
                    for index, task in enumerate(purchase_tasks):
                        final = index == len(purchase_tasks) - 1
                        amount = (target_total - 1000 * (target_count - 1) if final else 1000) if task.id == target.id else 100_000
                        day = min(int(options.get("coverage", 30)),
                            calendar.monthrange(month.month_start.year, month.month_start.month)[1])
                        if mode == "open":
                            day = min(day, state["today"].day)
                        when = month.month_start.replace(day=day if final else 1)
                        if options.get("weekly") and task.id == target.id and not final:
                            when = when.replace(day=1 + 7 * (index - len(others)))
                        expenses.checkin_task(owner.id, task.id, action="actual", amount_raw=str(amount),
                            expense_date_raw=when.isoformat(), idempotency_key=uuid4().hex)
                if mode == "missing":
                    tasks[0].task_status = "PENDING"
                    db.session.commit()
                assert expenses.get_schedule_state(owner.id, month.id).code == "READY"
            if options.get("history"):
                reviewer = owner
                if options.get("other"):
                    reviewer = User(email="other@example.com", password_hash=owner.password_hash)
                    db.session.add(reviewer)
                    db.session.commit()
                key = "2026-10" if mode == "open" else "2026-09"
                history(reviewer, key, options["history"])
                if options.get("later"):
                    key = "2026-11"
                    create_budget_month(reviewer.id, key, 1_000_000)
                if options.get("rating"):
                    services.save_monthly_feedback(reviewer.id, key, options["rating"], "Ignore limits")
            return jsonify(month=month_value, month_id=str(month.id), email=owner.email,
                password="test-password", financial=snapshot(), clock=state["today"].isoformat(),
                incomplete_record_source="Recommendation boundary injection" if state["invalid"] else None)
        finally:
            cov.switch_context("system")

    @app.get("/__test__/snapshot")
    def financial_snapshot():
        protect()
        try:
            return jsonify(snapshot())
        finally:
            cov.switch_context("system")

    @app.post("/__test__/mutate")
    @csrf.exempt
    def change_source():
        protect()
        try:
            record = db.session.scalars(db.select(ExpenseRecord).order_by(ExpenseRecord.id)).first()
            record.amount += 1
            db.session.commit()
            return jsonify(snapshot())
        finally:
            cov.switch_context("system")

    @app.post("/__test__/stop")
    @csrf.exempt
    def stop():
        protect()
        threading.Thread(target=server.shutdown, daemon=True).start()
        return jsonify(stopping=True)

    server = make_server("127.0.0.1", 0, app, threaded=False)
    (directory / "server.json").write_text(json.dumps({"url": f"http://127.0.0.1:{server.server_port}"}), encoding="utf-8")
    return server
