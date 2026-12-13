"""Serve a migrated, disposable Budget Companion database for Cypress."""

import argparse
import json
import os
import secrets
import sys
from datetime import date, datetime
from pathlib import Path
from uuid import uuid4

from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
os.environ.pop("DATABASE_URL", None)

from flask_migrate import upgrade

from app import create_app
from app.extensions import db
from app.modules.accounts.services import register_user
from app.modules.budget_periods import forms as period_forms
from app.modules.budget_periods.services import create_budget_month
from app.modules.budgets import services as budgets
from app.modules.expenses import presentation, services as expenses
from test_sprint4_budget_planning import D1_EXPENSES, _entry
from tools.database_safety import guard_sqlite_test_engine

TODAY = date(2026, 7, 30)
CHECKIN_DAY = TODAY.isoformat()


def create_plan(owner, month_key, *, confirm=False):
    month = create_budget_month(owner, month_key, 5_000_000)
    for name in ("Rent", "Electricity", "Water"):
        budgets.save_expense(owner, month.id, {
            "expense_name": name,
            "category_name": name,
            "priority": "P0",
            "allocation_frequency": "MONTHLY",
            "estimated_amount": 100_000,
            "due_day": 30,
        })
    plan = next(p for p in budgets.generate_budget_plans(owner, month.id)
                if p.plan_type == "BALANCED")
    if confirm:
        budgets.confirm_and_schedule(owner, month.id, plan.id)
    return month, plan


def create_record(owner, month, day, title, category, amount):
    expenses.create_unexpected_record(owner, {
        "budget_month_id": str(month.id),
        "title": title,
        "category": category,
        "priority": "P2",
        "expense_date": day,
        "amount": str(amount),
        "idempotency_key": uuid4().hex,
    })


def scheduled_month(owner, key, *, pending=()):
    month, _ = create_plan(owner, key, confirm=True)
    tasks = {}
    for task in expenses.ensure_tasks_for_month(owner, month.id):
        name = task.allocation.budget_expense.expense_name
        tasks[name] = str(task.id)
        if name not in pending:
            expenses.checkin_task(owner, task.id, action="no_expense")
    return month, tasks


def seed():
    # Mutating cases get their own user, so case order and standalone runs are independent.
    cases = {f"E2E-{number:02}": {} for number in range(1, 19)}
    owners = {}
    for case, data in cases.items():
        data.update(email=f"{case.lower()}@example.com", password=secrets.token_urlsafe(24))
        owners[case] = register_user(data["email"], data["password"]).id

    create_budget_month(owners["E2E-05"], "2026-11", 7_000_000)
    for case, funds in (("E2E-07", 7_000_000), ("E2E-08", 7_000_000), ("E2E-09", 2_000_000)):
        owner = owners[case]
        month = create_budget_month(owner, "2026-11", funds)
        for row in D1_EXPENSES:
            budgets.save_expense(owner, month.id, _entry(row))
        cases[case]["month"] = str(month.id)

    for case in ("E2E-10", "E2E-11", "E2E-12", "E2E-14"):
        month, tasks = scheduled_month(owners[case], "2026-07", pending=("Rent",))
        cases[case].update(month=str(month.id), rent=tasks["Rent"])

    month, _ = create_plan(owners["E2E-13"], "2026-07")
    cases["E2E-13"]["month"] = str(month.id)

    for case in ("E2E-15", "E2E-17", "E2E-18"):
        owner = owners[case]
        june, _ = scheduled_month(owner, "2026-06", pending=("Water",))
        july, _ = scheduled_month(owner, "2026-07", pending=("Rent",))
        create_record(owner, june, "2026-06-30", "June groceries", "June market", 300_000)
        create_record(owner, july, CHECKIN_DAY, "July bus pass", "July transport", 160_000)
        # Simulate a funded legacy period with a confirmed plan and unallocated funds.
        july.available_vnd = 6_000_000
        db.session.commit()
        cases[case].update(june=str(june.id), month=str(july.id))
    cases["E2E-15"]["other"] = cases["E2E-13"]["month"]

    month, draft = create_plan(owners["E2E-16"], "2026-07")
    cases["E2E-16"].update(month=str(month.id), draft=str(draft.id))
    return {"checkinDay": CHECKIN_DAY, "cases": cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ready", required=True, type=Path)
    args = parser.parse_args()
    database = args.ready.resolve().parent / "browser.sqlite"
    if database.exists():
        raise RuntimeError("The Cypress fixture requires a fresh database.")

    expenses.today_vn = presentation.today_vn = period_forms.today_vn = lambda: TODAY
    expenses.now_utc = presentation.now_utc = lambda: datetime(2026, 7, 30, 12)
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": secrets.token_hex(32),
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database}",
        "SESSION_COOKIE_SECURE": False,
        "WTF_CSRF_ENABLED": True,
    })
    with app.app_context():
        guard_sqlite_test_engine(db.engine, database)
        upgrade(directory=str(ROOT / "migrations"))
        fixtures = seed()

    server = make_server("127.0.0.1", 0, app, threaded=True)
    fixtures["url"] = f"http://127.0.0.1:{server.server_port}"
    staging = args.ready.with_suffix(".tmp")
    staging.write_text(json.dumps(fixtures), encoding="utf-8")
    staging.replace(args.ready)
    server.serve_forever()


if __name__ == "__main__":
    main()
