"""UC31 Dashboard reminders and their connection to Account and Expense."""

from datetime import date, datetime, timezone
from urllib.parse import urlsplit

import pytest

from app.extensions import db
from app.models import AssignedExpenseTask, User, UserPreference
from app.modules.budget_periods.services import create_budget_month
from app.modules.budgets import services as budgets
from app.modules.expenses import presentation, services as expenses


def seed_schedule(user_id, month_text, bills):
    month = create_budget_month(user_id, month_text, 2_000_000)
    required = [("Rent", None, True), ("Electricity", None, True), ("Water", None, True)]
    for name, due_day, recurring in required + bills:
        budgets.save_expense(user_id, month.id, {
            "expense_name": name, "category_name": "Bills", "estimated_amount": 120_000, "priority": "P0",
            "allocation_frequency": "MONTHLY", "due_day": due_day, "is_recurring": recurring,
        })
    plan = budgets.generate_budget_plans(user_id, month.id)[0]
    budgets.confirm_plan(user_id, month.id, plan.id)
    tasks = expenses.ensure_tasks_for_month(user_id, month.id)
    return month.id, {task.allocation.budget_expense.expense_name: task.id for task in tasks}


def financial_snapshot():
    return {
        table.name: db.session.execute(db.select(table).order_by(*table.primary_key.columns)).all()
        for table in db.metadata.sorted_tables
    }


def reminder_panel(response):
    assert response.status_code == 200
    return response.get_data(as_text=True).split('id="db-payment-reminders"', 1)[1].split("</section>", 1)[0]


@pytest.fixture
def schedule(app, client, monkeypatch):
    monkeypatch.setattr(expenses, "today_vn", lambda: date(2026, 12, 5))
    with app.app_context():
        owner = User(email="reminders@example.test", password_hash="not-used")
        other = User(email="other-reminders@example.test", password_hash="not-used")
        db.session.add_all((owner, other))
        db.session.commit()
        month, tasks = seed_schedule(owner.id, "2026-12", [
            ("Due today recurring", 5, True),
            ("Due later one-off", 8, False),
            ("Legacy unset payment", 7, True),
            ("Already paid bill", 6, True),
            ("No due date", None, True),
            ("Overdue bill", 4, True),
            ("Outside window bill", 9, True),
        ])
        expenses.set_payment_status(owner.id, tasks["Already paid bill"], "PAID")
        db.session.get(AssignedExpenseTask, tasks["Legacy unset payment"]).payment_status = None
        db.session.get(AssignedExpenseTask, tasks["Due today recurring"]).current_limit = 111_000
        db.session.commit()
        foreign, foreign_tasks = seed_schedule(other.id, "2026-12", [("Private foreign bill", 5, True)])
        data = (owner.id, month, tasks, foreign, foreign_tasks)
    with client.session_transaction() as session:
        session["user_id"] = str(data[0])
        session["active_budget_month_id"] = str(month)
    return data


def test_UC31_01_lists_due_tasks_in_order_and_dashboard_get_is_read_only(app, client, schedule):
    user_id, month, tasks, _, _ = schedule
    with app.app_context():
        assert db.session.get(User, user_id).preference is None
        before = financial_snapshot()

    panel = reminder_panel(client.get("/dashboard?lang=en&date=2026-12-04&progress=day"))
    names = ("Due today recurring", "Legacy unset payment", "Due later one-off")
    assert all(panel.count(name) == 1 for name in names)
    assert [panel.index(name) for name in names] == sorted(panel.index(name) for name in names)
    assert panel.count("Unpaid") == 3
    assert "Due today" in panel and ">2026-12-05</time>" in panel
    assert "Planned amount <strong>111,000 ₫</strong>" in panel
    assert f"budget_month_id={month}" in panel and f"#payment-{tasks[names[0]]}" in panel
    assert "2026-12-08" in panel

    with app.app_context():
        assert financial_snapshot() == before


def test_UC31_02_empty_month_has_no_reminders(client, monkeypatch, schedule):
    monkeypatch.setattr(expenses, "today_vn", lambda: date(2026, 12, 10))
    panel = reminder_panel(client.get("/dashboard?lang=en"))
    assert "No unpaid payments are due today or in the next three days in this budget month." in panel
    assert "db-reminder-link" not in panel


def test_UC31_03_excludes_missing_and_out_of_window_due_dates(client, schedule):
    panel = reminder_panel(client.get("/dashboard"))
    assert "Due later one-off" in panel
    assert all(name not in panel for name in ("No due date", "Overdue bill", "Outside window bill"))


def test_UC31_04_existing_payment_status_action_hides_paid_bill(app, client, schedule):
    _, _, tasks, _, _ = schedule
    task_id = tasks["Due today recurring"]
    with app.app_context():
        before = financial_snapshot()

    response = client.post(f"/expenses/tasks/{task_id}/payment-status", data={
        "payment_status": "PAID", "view": "day", "date": "2026-12-05",
    })
    assert response.status_code == 302 and urlsplit(response.location).path == "/expenses"
    panel = reminder_panel(client.get("/dashboard"))
    assert "Due today recurring" not in panel and "Already paid bill" not in panel
    assert "Due later one-off" in panel

    with app.app_context():
        after = financial_snapshot()
        task = db.session.get(AssignedExpenseTask, task_id)
        assert task.payment_status == "PAID"
        task_rows = AssignedExpenseTask.__tablename__
        assert {name: rows for name, rows in after.items() if name != task_rows} == {
            name: rows for name, rows in before.items() if name != task_rows
        }
        assert [row for row in after[task_rows] if row.id != task_id] == [
            row for row in before[task_rows] if row.id != task_id
        ]
        old_row = next(row for row in before[task_rows] if row.id == task_id)
        new_row = next(row for row in after[task_rows] if row.id == task_id)
        assert dict(new_row._mapping) == dict(old_row._mapping, payment_status="PAID")


def test_UC31_05_foreign_month_is_denied_and_lists_are_isolated(app, client, schedule):
    _, month, _, foreign, foreign_tasks = schedule
    owner_panel = reminder_panel(client.get(f"/dashboard?budget_month_id={month}"))
    assert "Private foreign bill" not in owner_panel
    denied = client.get(f"/dashboard?budget_month_id={foreign}")
    assert denied.status_code == 404
    assert b"Private foreign bill" not in denied.data
    response = client.post(f"/expenses/tasks/{foreign_tasks['Private foreign bill']}/payment-status",
                           data={"payment_status": "PAID"})
    assert response.status_code == 404
    assert app.test_client().get("/dashboard").status_code == 302


def test_payment_reminder_checkbox_controls_dashboard_without_changing_financial_data(app, client, schedule):
    user_id, month, _, _, _ = schedule
    disabled = client.post("/account/notification-preferences", data={
        "notification_settings": "1", "budget_alerts_enabled": "y",
    })
    assert disabled.status_code == 303
    response = client.get(f"/dashboard?budget_month_id={month}")
    assert response.status_code == 200 and b'data-db-value="spent"' in response.data
    assert b'id="db-payment-reminders"' not in response.data

    enabled = client.post("/account/notification-preferences", data={
        "notification_settings": "1", "payment_reminders_enabled": "y",
    })
    assert enabled.status_code == 303
    with app.app_context():
        preference = db.session.get(User, user_id).preference
        assert preference.payment_reminders_enabled and not preference.budget_alerts_enabled
        before = financial_snapshot()
    response = client.get(f"/dashboard?budget_month_id={month}")
    assert "Due today recurring" in reminder_panel(response)
    assert b'data-db-value="spent"' in response.data and b'data-db-value="planned"' in response.data
    assert b"recommendations" in response.data
    with app.app_context():
        assert financial_snapshot() == before


@pytest.mark.parametrize(("lang", "heading", "status", "due", "display_date", "amount_label", "amount"), [
    ("en", "Payment reminders", "Unpaid", "Due today", "2026-12-05", "Planned amount", "111,000 ₫"),
    ("vi", "Nhắc thanh toán", "Chưa thanh toán", "Đến hạn hôm nay", "05/12/2026", "Số tiền dự kiến", "111.000 ₫"),
])
def test_payment_reminder_localization(client, schedule, lang, heading, status, due, display_date, amount_label, amount):
    panel = reminder_panel(client.get(f"/dashboard?lang={lang}"))
    assert heading in panel and status in panel and due in panel and amount_label in panel
    assert f'<time datetime="2026-12-05">{display_date}</time>' in panel and amount in panel


@pytest.mark.parametrize(("today", "current", "next_month"), [
    (date(2026, 12, 30), "2026-12", "2027-01"),
    (date(2028, 2, 28), "2028-02", "2028-03"),
])
def test_payment_reminder_window_crosses_month_and_year_with_selected_month_scope(
    app, client, monkeypatch, today, current, next_month,
):
    monkeypatch.setattr(expenses, "today_vn", lambda: today)
    with app.app_context():
        user = User(email="boundary-reminder@example.test", password_hash="not-used")
        db.session.add(user)
        db.session.commit()
        current_id, _ = seed_schedule(user.id, current, [("Last day of month", 31, True)])
        next_id, _ = seed_schedule(user.id, next_month, [("Third day ahead", 2, False), ("Fourth day ahead", 3, True)])
        user_id = user.id
    with client.session_transaction() as session:
        session["user_id"] = str(user_id)
    current_panel = reminder_panel(client.get(f"/dashboard?budget_month_id={current_id}"))
    assert "Last day of month" in current_panel and "Third day ahead" not in current_panel
    next_panel = reminder_panel(client.get(f"/dashboard?budget_month_id={next_id}"))
    assert "Third day ahead" in next_panel and "Fourth day ahead" not in next_panel
    assert "Last day of month" not in next_panel


def test_reminder_day_rolls_over_at_vietnam_midnight(client, schedule, monkeypatch):
    instant = datetime(2026, 12, 4, 17, tzinfo=timezone.utc)

    class FrozenClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return instant.astimezone(tz)

    monkeypatch.setattr(presentation, "datetime", FrozenClock)
    monkeypatch.setattr(expenses, "today_vn", presentation.today_vn)
    panel = reminder_panel(client.get("/dashboard?lang=en"))
    assert "Due today recurring" in panel and "Overdue bill" not in panel
    assert "Due today" in panel
