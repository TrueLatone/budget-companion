import json
import os
import sys
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from flask_migrate import upgrade

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))

from app import create_app
from app.extensions import db
from app.models import BudgetMonth
from app.modules.accounts.services import register_user
from app.modules.budgets import services as budgets
from test_monthly_setup_reuse import BASE_SETUP
from test_sprint4_budget_planning import D2_EXPENSES, _entry


def new_month(owner, year, month, funds, start=1):
    period = BudgetMonth(user_id=owner, month_start=date(year, month, 1),
                         tracking_start_date=date(year, month, start), available_vnd=funds)
    db.session.add(period)
    db.session.commit()
    return str(period.id)


with TemporaryDirectory() as directory:
    fixture = Path(directory) / 'budget.sqlite'
    app = create_app(dict(TESTING=True, SECRET_KEY='browser-budget-local', SQLALCHEMY_DATABASE_URI=f'sqlite:///{fixture}'))
    with app.app_context():
        upgrade()
        owner = register_user('budget-browser@example.com', 'budget-browser-local-password').id
        viewer = register_user('budget-language@example.com', 'budget-browser-local-password').id
        target_owner = register_user('budget-target@example.com', 'budget-browser-local-password').id
        d2 = new_month(owner, 2026, 11, 7_000_000, start=6)
        december = new_month(owner, 2026, 12, 4_000_000)
        january = new_month(owner, 2027, 1, 7_000_000)
        february = new_month(owner, 2027, 2, 7_000_000)
        d4 = new_month(viewer, 2026, 12, 7_000_000)
        d4_new = new_month(viewer, 2027, 1, 6_000_000)
        target_month = new_month(target_owner, 2026, 12, 7_000_000)
        for row in D2_EXPENSES:
            budgets.save_expense(owner, d2, _entry(row))
        plans = budgets.generate_budget_plans(owner, d2)
        plan = next(candidate for candidate in plans if candidate.plan_type == 'BALANCED')
        budgets.confirm_and_schedule(owner, d2, plan.id)
        food = next(allocation for allocation in plan.allocations if allocation.budget_expense.expense_name == 'Food')
        task = next(task for task in food.tasks if task.assigned_date == date(2026, 11, 6))
        ids = dict(d2=d2, december=december, january=january, february=february, d4=d4,
                   reuseMonth=d4_new, targetMonth=target_month,
                   fixture=str(fixture), foodTask=task.id.hex, initialFood=task.original_limit)

    client = app.test_client()
    with client.session_transaction() as session:
        session['user_id'] = str(viewer)
    with app.app_context():
        app.config['WTF_CSRF_ENABLED'] = False
        assert client.post(f'/budget/{d4}/plans/generate', data=BASE_SETUP).status_code == 302
        app.config['WTF_CSRF_ENABLED'] = True
        plan = next(plan for plan in budgets.list_plans(viewer, d4) if plan.plan_type == 'BALANCED')
        budgets.confirm_and_schedule(viewer, d4, plan.id)

    output = Path(os.environ.get('BUDGET_BROWSER_FIXTURE', ROOT / 'instance/browser-fixture.json'))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(ids), encoding='utf-8')
    app.run(port=int(os.environ.get('BUDGET_BROWSER_PORT', '5020')))
