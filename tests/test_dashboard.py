"""KAN-25 connects Thien's workspace to real Budget/Expense/Recommendation data."""

from datetime import date, datetime
from html.parser import HTMLParser
import re
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import pytest
from flask import template_rendered
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import User, BudgetMonth, BudgetPlan, ExpenseRecord
from app.modules.budget_periods.services import create_budget_month, update_available_vnd
from app.modules.budgets import services as budgets
from app.modules.budgets.suggestions import SUGGESTED_EXPENSES
from app.modules.expenses import services as expenses, presentation
from app.modules.recommendations import services as recommendations
from app.modules.dashboard import services


def snapshot():
    return {table.name: list(db.session.execute(db.select(table).order_by(*table.primary_key.columns)))
            for table in db.metadata.sorted_tables}


@pytest.fixture
def setup(app, client, monkeypatch):
    monkeypatch.setattr(expenses, "today_vn", lambda: date(2026, 11, 3))
    monkeypatch.setattr(recommendations, "today_vn", lambda: date(2026, 11, 3))
    monkeypatch.setattr(presentation, "now_utc", lambda: datetime(2026, 11, 3, 12))
    with app.app_context():
        owner = User(email="workspace@example.com", password_hash=generate_password_hash("test-password"))
        other = User(email="private-workspace@example.com", password_hash="test-only")
        db.session.add_all([owner, other])
        db.session.commit()
        month = create_budget_month(owner.id, "2026-10", 5_000_000, date(2026, 10, 15), planning_unit=1)
        later = create_budget_month(owner.id, "2026-11", 500_003, planning_unit=1)
        foreign = create_budget_month(other.id, "2026-10", 99_000_000, planning_unit=1)
        budgets.apply_suggested_expenses(owner.id, month.id, [s.key for s in SUGGESTED_EXPENSES if s.selected], {
            s.key: {"estimated_amount": s.example_amount} for s in SUGGESTED_EXPENSES
        })
        budgets.save_expense(owner.id, month.id, dict(expense_name="Entertainment", category_name="Fun", priority="P2", allocation_frequency="MONTHLY"))
        plans = budgets.generate_budget_plans(owner.id, month.id)
        data = dict(user=owner.id, other=other.id, month=month.id, later=later.id, foreign=foreign.id, plan=plans[1].id)
    with client.session_transaction() as session:
        session["user_id"] = str(data["user"])
        session["active_budget_month_id"] = str(data["month"])
    return data


def schedule(data):
    budgets.confirm_plan(data["user"], data["month"], data["plan"])
    return expenses.ensure_tasks_for_month(data["user"], data["month"])


def actual(data, task, amount="100"):
    return expenses.checkin_task(data["user"], task.id, action="actual", amount_raw=amount, idempotency_key=uuid4().hex)


def page(app, client, url):
    context = {}
    def capture(sender, template, context: dict, **kw):
        result.update(context)
    result = context
    with template_rendered.connected_to(capture, app):
        response = client.get(url)
    assert response.status_code == 200
    return response, context


def test_dashboard_no_confirmation_never_uses_drafts_or_sample_finances(app, client, setup):
    with app.app_context():
        before = snapshot()
        view = services.build_dashboard(setup["user"], setup["month"])
        assert view["planned"] is view["savings"] is view["remaining"] is None
        assert view["unallocated"] == 5_000_000 and view["spent"] == 0
        assert view["schedule_state"].code == "UNCONFIRMED"
    response, _ = page(app, client, "/dashboard")
    assert b"Example data" not in response.data and b"Browser preview" not in response.data
    assert b"workspace.css" in response.data and b"dashboard.css" in response.data
    assert b'data-db-funding-notice="unallocated"' in response.data
    assert "You have 5,000,000 ₫ in unallocated funds." in response.get_data(as_text=True)
    with app.app_context():
        assert snapshot() == before


def test_confirm_schedule_and_calendar_connect_to_dashboard(app, client, setup):
    assert client.post(f"/budget/{setup['month']}/plans/{setup['plan']}/confirm").status_code == 302
    response, context = page(app, client, "/dashboard")
    assert context["view"]["schedule_state"].code == "READY"
    assert context["view"]["planned"] == 4_360_000
    assert context["view"]["savings"] == 640_000 and context["view"]["remaining"] is None
    assert context["view"]["unallocated"] == 0
    assert b"data-db-funding-notice" not in response.data
    assert client.post(f"/expenses/months/{setup['month']}/schedule").status_code == 302
    _, context = page(app, client, "/dashboard")
    assert context["view"]["task_count"] == 24 and context["view"]["missing"] == 24
    assert context["view"]["schedule_state"].code == "READY"
    calendar = client.get(f"/expenses?budget_month_id={setup['month']}&view=month")
    assert b"Food" in calendar.data and b"active periods" in calendar.data


def test_checkins_unexpected_and_funds_additions_update_real_dashboard_correctly(app, client, setup):
    with app.app_context():
        tasks = schedule(setup)
        food = next(task for task in tasks if task.allocation.budget_expense.expense_name == "Food")
        task_id = food.id
    assert client.post(f"/expenses/tasks/{task_id}/checkin", data={"action": "actual", "amount": "100", "idempotency_key": uuid4().hex}).status_code == 302
    with app.app_context():
        expenses.create_unexpected_record(setup["user"], dict(budget_month_id=str(setup["month"]), title="Real repair", category="Repairs",
            priority="P2", amount="23", expense_date="2026-10-20", idempotency_key=uuid4().hex))
        db.session.add(ExpenseRecord(budget_month_id=setup["month"], amount=1_000_000, record_type="FUNDS_ADDED", expense_date=date(2026, 10, 20)))
        db.session.commit()
        before = snapshot()
    response, context = page(app, client, "/dashboard")
    view = context["view"]
    assert view["spent"] == 123 and view["remaining"] is None
    assert view["unallocated"] == 0 and b"data-db-funding-notice" not in response.data
    assert {row["priority"]: row["spent"] for row in view["groups"]} == {"P0": 0, "P1": 100, "P2": 23}
    assert len(view["records"]) == 2 and sum(row["amount"] for row in view["breakdown"]) == 123
    assert sum(row["share"] for row in view["breakdown"]) == 1000
    assert b"Real repair" in response.data and b"FUNDS_ADDED" not in response.data
    with app.app_context():
        assert snapshot() == before


def test_explicit_no_expense_and_recorded_status_enable_known_balance_only_when_complete(app, setup):
    with app.app_context():
        tasks = schedule(setup)
        actual(setup, tasks[0], "123")
        assert services.build_dashboard(setup["user"], setup["month"])["remaining"] is None
        for task in tasks[1:]:
            expenses.checkin_task(setup["user"], task.id, action="no_expense")
        view = services.build_dashboard(setup["user"], setup["month"])
        assert view["data_complete"] and view["remaining"] == view["planned"] - 123
        assert view["counts"]["no_expense"] == 23 and view["missing"] == 0
        assert view["completeness"]["status"] == "INSUFFICIENT"  # F18 readiness is a different question.


def test_savings_and_unallocated_funds_never_double_count_saved_plan(app, client, setup):
    with app.app_context():
        tasks = schedule(setup)
        month = budgets.get_month(setup["user"], setup["month"])
        # Historical data from before the funding lock.
        month.available_vnd = 6_000_000
        db.session.commit()
        view = services.build_dashboard(setup["user"], setup["month"])
        assert view["spent"] == 0 and view["unallocated"] == 1_000_000
        actual(setup, tasks[0])
        view = services.build_dashboard(setup["user"], setup["month"])
        assert view["planned"] == 4_360_000 and view["saved_total"] == 5_000_000
        assert view["savings"] == 640_000 and view["available"] == 6_000_000
        assert view["spent"] == 100 and view["unallocated"] == 1_000_000 and view["funding_shortfall"] == 0
        assert view["remaining"] is None  # 6M funding is not a spending balance.

    url = f"/dashboard?budget_month_id={setup['month']}"
    response, _ = page(app, client, url + "&lang=vi")
    markup = response.get_data(as_text=True)
    assert "Bạn có 1.000.000 ₫ chưa phân bổ." in markup
    assert "Khoản tiền này nằm ngoài kế hoạch tháng đã xác nhận." in markup
    assert "Hãy lập và xác nhận kế hoạch ngân sách tháng." not in markup
    assert "Xem kế hoạch đã xác nhận" in markup
    link = WorkspaceLinks(markup).funding_link
    target = urlsplit(link)
    assert target.path == "/budget"
    assert parse_qs(target.query) == {"budget_month_id": [str(setup["month"])], "lang": ["vi"]}
    locked = client.get(link)
    assert locked.status_code == 200 and b"bp-confirmed" in locked.data

    response, _ = page(app, client, url + "&lang=en")
    markup = response.get_data(as_text=True)
    assert "You have 1,000,000 ₫ in unallocated funds." in markup
    assert "These funds are outside the confirmed monthly plan." in markup
    assert "View confirmed plan" in markup and "Set up budget" not in markup

    with app.app_context():
        month = budgets.get_month(setup["user"], setup["month"])
        # Historical data from before the funding lock.
        month.available_vnd = 4_000_000
        db.session.commit()

    for locale, message in (
        ("vi", "Nguồn tiền thiếu 1.000.000 ₫ so với kế hoạch đã xác nhận."),
        ("en", "Available funds are 1,000,000 ₫ below the confirmed plan."),
    ):
        response, context = page(app, client, url + f"&lang={locale}")
        view = context["view"]
        assert view["funding_shortfall"] == 1_000_000 and view["unallocated"] == 0
        assert view["saved_total"] == 5_000_000
        markup = response.get_data(as_text=True)
        assert message in markup
        assert 'data-db-funding-notice="shortfall"' in markup
        assert 'data-db-funding-notice="unallocated"' not in markup
        assert WorkspaceLinks(markup).funding_link is None


def test_dashboard_missing_tasks_and_unknown_checkins_never_produce_zero_remaining(app, setup):
    with app.app_context():
        tasks = schedule(setup)
        for task in tasks:
            expenses.checkin_task(setup["user"], task.id, action="no_expense")
        assert services.build_dashboard(setup["user"], setup["month"])["data_complete"]
        db.session.delete(tasks[0])
        db.session.commit()
        view = services.build_dashboard(setup["user"], setup["month"])
        assert not view["data_complete"] and view["remaining"] is None
        assert view["schedule_state"].code == "INCOMPLETE"


def test_recent_transactions_are_owned_sorted_and_escaped(app, client, setup):
    with app.app_context():
        expenses.create_unexpected_record(setup["user"], dict(budget_month_id=str(setup["month"]), title="<script>bad()</script>", category="Repairs",
            priority="P1", amount="7", expense_date="2026-10-20", idempotency_key=uuid4().hex))
        expenses.create_unexpected_record(setup["other"], dict(budget_month_id=str(setup["foreign"]), title="Private transaction", category="Private category",
            priority="P2", amount="99999", expense_date="2026-10-21", idempotency_key=uuid4().hex))
        before = snapshot()
    response, context = page(app, client, "/dashboard")
    assert context["view"]["spent"] == 7
    assert b'id="db-recent-list"' in response.data
    assert b'id="db-view-all"' not in response.data and b'id="db-history-dialog"' not in response.data
    assert b"&lt;script&gt;bad()&lt;/script&gt;" in response.data and b"<script>bad()" not in response.data
    assert b"Private transaction" not in response.data and b"Private category" not in response.data
    assert client.get(f"/dashboard?budget_month_id={setup['foreign']}").status_code == 404
    with app.app_context():
        assert snapshot() == before


@pytest.mark.parametrize("query", ["month=2026-13", "month=bad", "budget_month_id=bad", "month=2025-01"])
def test_dashboard_rejects_invalid_or_unowned_months_without_sample_fallback(client, setup, query):
    assert client.get("/dashboard?" + query).status_code == 404


class WorkspaceLinks(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.links = {}
        self.language_links = []
        self.funding_link = None
        self.feed(html)
    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "a" and "data-workspace-page" in attrs:
            self.links[attrs["data-workspace-page"]] = attrs["href"]
        if tag == "a" and attrs.get("hreflang") in ("en", "vi"):
            self.language_links.append(attrs["href"])
        if tag == "a" and "db-funding-link" in attrs.get("class", "").split():
            self.funding_link = attrs["href"]


@pytest.mark.parametrize(("locale", "heading", "description", "link_text"), [
    ("vi", "Bạn có 500.003 ₫ chưa phân bổ.", "Hãy lập và xác nhận kế hoạch ngân sách tháng.", "Lập kế hoạch ngân sách"),
    ("en", "You have 500,003 ₫ in unallocated funds.", "Create and confirm your monthly budget plan.", "Set up budget"),
])
def test_dashboard_unallocated_setup_link_follows_month_and_language(
    app, client, setup, locale, heading, description, link_text,
):
    # The session starts in October with generated drafts. November has funds only.
    response, context = page(app, client, f"/dashboard?budget_month_id={setup['later']}&lang={locale}")
    view = context["view"]
    assert view["plan"] is None and view["planned"] is None
    assert view["schedule_state"].code == "NO_EXPENSES"
    assert view["unallocated"] == 500_003
    markup = response.get_data(as_text=True)
    assert heading in markup and description in markup and link_text in markup
    assert re.findall(r'data-db-value="(planned|spent|remaining)"', markup) == ["planned", "spent", "remaining"]
    assert markup.index('class="ws-card db-metrics"') < markup.index('data-db-funding-notice') < markup.index('class="db-grid"')

    funding_link = WorkspaceLinks(markup).funding_link
    target = urlsplit(funding_link)
    assert target.path == "/budget"
    assert parse_qs(target.query) == {"budget_month_id": [str(setup["later"])], "lang": [locale]}
    budget, budget_context = page(app, client, funding_link)
    assert budget_context["month"].id == setup["later"] and not budget_context["locked"]
    assert f'<html lang="{locale}">'.encode() in budget.data


@pytest.mark.parametrize("path", ["/dashboard", "/budget", "/expenses", "/recommendations"])
def test_workspace_navigation_preserves_owned_selected_month_on_all_four_pages(app, client, setup, path):
    with client.session_transaction() as session:
        session["active_budget_month_id"] = str(setup["later"])
    response = client.get(path + f"?budget_month_id={setup['month']}")
    assert response.status_code == 200
    markup = WorkspaceLinks(response.get_data(as_text=True))
    assert set(markup.links) == {"dashboard", "budgets", "expenses", "recommendations"}
    for destination in markup.links.values():
        assert parse_qs(urlsplit(destination).query)["budget_month_id"] == [str(setup["month"])]
        assert client.get(destination).status_code == 200
    assert b"workspace-sidebar" in response.data and b"workspace.js" in response.data
    assert all(str(setup["month"]) in url for url in markup.language_links)


def test_workspace_month_alias_and_date_history_keep_the_same_context(app, client, setup):
    for path in ("/dashboard?month=2026-10", "/budget?month=2026-10", "/expenses/history?start=2026-10-15&end=2026-10-31"):
        response = client.get(path)
        assert response.status_code == 200
        assert all(str(setup["month"]) in url for url in WorkspaceLinks(response.get_data(as_text=True)).links.values())
    assert client.get("/budget?month=2026-13").status_code == 404


@pytest.mark.parametrize("locale", ["en", "vi"])
def test_workspace_dashboard_and_budget_preserve_language_and_month(client, setup, locale):
    response = client.get(f"/dashboard?budget_month_id={setup['month']}&lang={locale}")
    assert f'<html lang="{locale}">'.encode() in response.data
    heading = "Spending changes" if locale == "en" else "Biến động chi tiêu"
    assert f'id="db-balance-title">{heading}</h2>'.encode() in response.data
    assert b"db-funding-card" not in response.data
    response = client.get(f"/budget?budget_month_id={setup['month']}")
    assert f'<html lang="{locale}">'.encode() in response.data
    assert ("Expense name" if locale == "en" else "Tên khoản chi").encode() in response.data


def test_dashboard_language_switch_keeps_selected_month_day_and_chart_windows(app, client, setup):
    with app.app_context():
        create_budget_month(setup["user"], "2026-04", 0)

    month_id = setup["later"]
    url = f"/dashboard?budget_month_id={month_id}&chart=trend&progress=day&date=2026-11-02"
    vietnamese, context = page(app, client, url + "&history_offset=1&trend_offset=2&lang=vi")
    vi_markup = vietnamese.get_data(as_text=True)
    lang_links = WorkspaceLinks(vi_markup).language_links
    en_url = next(href for href in lang_links if parse_qs(urlsplit(href).query)["lang"] == ["en"])
    assert parse_qs(urlsplit(en_url).query) == {
        "budget_month_id": [str(month_id)], "chart": ["trend"], "progress": ["day"],
        "date": ["2026-11-02"], "history_offset": ["1"], "trend_offset": ["2"], "lang": ["en"],
    }
    english, en_context = page(app, client, en_url)
    spending = context["view"]["spending"]
    assert en_context["view"]["spending"] == spending
    assert en_context["view"]["progress_day"] == date(2026, 11, 2)
    assert (en_context["chart_tab"], en_context["progress_tab"]) == ("trend", "day")
    en_markup = english.get_data(as_text=True)
    assert 'aria-valuetext="Tháng 7 2026 – Tháng 9 2026"' in vi_markup
    assert 'aria-valuetext="July 2026 – September 2026"' in en_markup
    assert 'aria-valuetext="May 2026 – October 2026"' in en_markup
    assert 'name="lang" value="en"' in en_markup


@pytest.mark.parametrize(("locale", "display_date", "tracking_date", "status", "measure"), [
    ("vi", "20/10/2026", "15/10/2026", "đã xác nhận không phát sinh", "giao dịch"),
    ("en", "2026-10-20", "2026-10-15", "confirmed no spending", "transactions"),
])
def test_dashboard_localizes_system_copy_without_changing_user_text(
    app, client, setup, locale, display_date, tracking_date, status, measure,
):
    with app.app_context():
        tasks = schedule(setup)
        expenses.checkin_task(setup["user"], tasks[0].id, action="no_expense")
        expenses.create_unexpected_record(setup["user"], {
            "budget_month_id": str(setup["month"]), "title": "Cà phê buổi sáng", "category": "Quán quen",
            "priority": "P2", "amount": "60", "expense_date": "2026-10-20", "idempotency_key": uuid4().hex,
        })

    response, context = page(app, client, f"/dashboard?budget_month_id={setup['month']}&lang={locale}")
    markup = response.get_data(as_text=True)
    assert "Cà phê buổi sáng" in markup and "Quán quen" in markup
    assert f'<time datetime="2026-10-20">{display_date}</time>' in markup
    assert f'<time datetime="2026-10-15">{tracking_date}</time>' in markup
    assert f"1 {status}" in markup and f"/10 {measure}" in markup
    assert "UNRECORDED" not in markup and "NO_EXPENSE" not in markup and "F18:" not in markup
    rate = str(context["view"]["completeness"]["completeness_rate"] * 100)
    assert (rate.replace(".", ",") if locale == "vi" else rate) + "%" in markup


def test_zero_data_account_and_empty_owned_month_render_no_demo(client, app):
    with app.app_context():
        owner = User(email="empty-workspace@example.com", password_hash="test-only")
        db.session.add(owner)
        db.session.commit()
        owner_id = owner.id
    with client.session_transaction() as session:
        session["user_id"] = str(owner_id)
    assert b"No Budget Month yet" in client.get("/dashboard").data
    with app.app_context():
        month = create_budget_month(owner_id, "2026-10", 0, planning_unit=1)
        month_id = month.id
    response, context = page(app, client, f"/dashboard?budget_month_id={month_id}")
    assert context["view"]["available"] == 0 and context["view"]["remaining"] is None
    assert context["view"]["unallocated"] == 0 and b"data-db-funding-notice" not in response.data
    assert context["view"]["records"] == [] and b"Example data" not in response.data


def dashboard_unexpected(user_id, month_id, day, amount):
    return expenses.create_unexpected_record(user_id, dict(
        budget_month_id=str(month_id), title="Recorded spending", category="Repairs",
        priority="P2", amount=str(amount), expense_date=day, idempotency_key=uuid4().hex,
    ))


def test_dashboard_donut_uses_only_selected_month_spending_and_localizes_shares(app, client, setup):
    with app.app_context():
        user_id = setup["user"]
        for category, amount in (("Food", 120_600), ("Transport", 79_399), ("Coffee", 1)):
            expenses.create_unexpected_record(user_id, dict(
                budget_month_id=str(setup["month"]), title=category, category=category,
                priority="P1", amount=str(amount), expense_date="2026-10-20", idempotency_key=uuid4().hex,
            ))

    november = f"/dashboard?chart=breakdown&budget_month_id={setup['later']}"
    empty, _ = page(app, client, november + "&lang=vi")
    assert 'class="db-chart-track"' in empty.get_data(as_text=True)
    assert 'class="db-chart-percent"' not in empty.get_data(as_text=True)

    with app.app_context():
        dashboard_unexpected(setup["user"], setup["later"], "2026-11-02", 77)

    october = f"/dashboard?chart=breakdown&budget_month_id={setup['month']}"
    response, context = page(app, client, october + "&lang=vi")
    assert context["view"]["spent"] == 200_000
    assert [category["share"] for category in context["view"]["breakdown"]] == [603, 397, 0]
    markup = response.get_data(as_text=True)
    assert re.findall(r'class="db-chart-percent">([^<]+)', markup) == ["60,3%", "39,7%"]
    assert 'class="db-category-share">&lt;0,1%' in markup
    assert markup.count('class="db-chart-slice"') == 2

    markup = client.get(october + "&lang=en").get_data(as_text=True)
    assert re.findall(r'class="db-chart-percent">([^<]+)', markup) == ["60.3%", "39.7%"]

    response, context = page(app, client, november + "&lang=vi")
    assert context["view"]["spent"] == 77
    assert re.findall(r'class="db-chart-percent">([^<]+)', response.get_data(as_text=True)) == ["100%"]


def test_dashboard_category_details_show_all_actual_categories_behind_disclosure(app, client, setup):
    rows = [("Meals", 60_000), ("Transport", 25_000), ("Coffee", 15_000),
            ("Books", 10_000), ("Fuel", 9_000), ("Repairs", 8_000)]
    with app.app_context():
        for category, amount in rows:
            expenses.create_unexpected_record(setup["user"], dict(
                budget_month_id=str(setup["month"]), title=category, category=category,
                priority="P1", amount=str(amount), expense_date="2026-10-20", idempotency_key=uuid4().hex,
            ))
        dashboard_unexpected(setup["user"], setup["later"], "2026-11-02", 11_000)

    url = f"/dashboard?chart=breakdown&lang=vi&budget_month_id={setup['month']}"
    response, context = page(app, client, url)
    view = context["view"]
    assert [(row["name"], row["amount"]) for row in view["category_details"]] == rows
    assert len(view["breakdown"]) == 4
    assert view["breakdown"][-1]["id"] == "other" and view["breakdown"][-1]["amount"] == 27_000

    markup = response.get_data(as_text=True)
    assert '<details class="db-category-details">' in markup
    assert "Chi tiết từng danh mục (6)" in markup
    summaries = re.findall(r'<summary>\s*<span class="db-category-name">.*?</summary>', markup, re.S)
    assert len(summaries) == len(rows)
    for (category, amount), summary in zip(rows, summaries):
        assert f"<span>{category}</span>" in summary
        assert f'{amount:,}'.replace(",", ".") + " ₫" in summary


def test_dashboard_category_transactions_include_every_selected_month_record(app, client, setup):
    def log_expense(user_id, month_id, title, category, day, amount):
        expenses.create_unexpected_record(user_id, dict(
            budget_month_id=str(month_id), title=title, category=category,
            priority="P1", amount=str(amount), expense_date=day, idempotency_key=uuid4().hex,
        ))

    with app.app_context():
        for index in range(21):
            log_expense(setup["user"], setup["month"], f"Meal {index + 1:02}", "Meals",
                        f"2026-10-{15 + index % 17:02}", 10_000)
        log_expense(setup["user"], setup["month"], "Parking", "Transport", "2026-10-24", 5_000)
        log_expense(setup["user"], setup["later"], "November meal", "Meals", "2026-11-02", 50_000)
        log_expense(setup["other"], setup["foreign"], "Private meal", "Meals", "2026-10-23", 99_000)

    url = f"/dashboard?chart=breakdown&lang=vi&budget_month_id={setup['month']}"
    response, context = page(app, client, url)
    meals, transport = context["view"]["category_details"]
    assert (meals["name"], meals["amount"]) == ("Meals", 210_000)
    assert len(meals["records"]) == 21
    assert {record["title"] for record in meals["records"]} == {f"Meal {index + 1:02}" for index in range(21)}
    dates = [record["date"] for record in meals["records"]]
    assert dates == sorted(dates, reverse=True)
    assert [record["title"] for record in transport["records"]] == ["Parking"]

    markup = response.get_data(as_text=True)
    assert '<time datetime="2026-10-31">31/10/2026</time>' in markup
    assert "November meal" not in markup and "Private meal" not in markup
    category_lists = re.findall(r'<ul class="db-category-records"[^>]*>(.*?)</ul>', markup, re.S)
    assert [section.count("data-record-id=") for section in category_lists] == [21, 1]


def test_dashboard_compares_equal_calendar_dates_and_separates_full_month_total(app, client, setup, monkeypatch):
    today = date(2026, 7, 10)
    monkeypatch.setattr(expenses, "today_vn", lambda: today)
    monkeypatch.setattr(presentation, "now_utc", lambda: datetime(2026, 7, 10, 12))
    user_id = setup["user"]
    with app.app_context():
        june, july = [create_budget_month(user_id, key, 1_000_000) for key in ("2026-06", "2026-07")]
        june_id, july_id = june.id, july.id
        for month in (june, july):
            for name in ("Rent", "Electricity", "Water"):
                budgets.save_expense(user_id, month.id, dict(
                    expense_name=name, category_name=name, priority="P0",
                    allocation_frequency="MONTHLY", estimated_amount=100_000,
                ))
            budgets.save_expense(user_id, month.id, dict(
                expense_name="Food", category_name="Groceries", priority="P1", allocation_frequency="DAILY",
            ))
            plan = budgets.generate_budget_plans(user_id, month.id)[0]
            budgets.confirm_plan(user_id, month.id, plan.id)
            for task in expenses.ensure_tasks_for_month(user_id, month.id):
                if task.assigned_date <= today:
                    expenses.checkin_task(user_id, task.id, action="no_expense")
        dashboard_unexpected(user_id, june_id, "2026-06-10", 80_000)
        dashboard_unexpected(user_id, june_id, "2026-06-11", 220_000)
        dashboard_unexpected(user_id, july_id, "2026-07-10", 100_000)

    url = f"/dashboard?budget_month_id={july_id}&lang=vi"
    response, context = page(app, client, url)
    spending = context["view"]["spending"]
    trend = spending["trend"]["points"]
    assert [point["start"].month for point in trend] == [5, 6, 7]
    assert [point["observed"] for point in trend] == [None, 300_000, 100_000]
    history = spending["same_period"]["points"]
    assert len(history) == 6
    older, selected = history[-2:]
    assert (older["total"], older["same"]) == (300_000, 80_000)
    assert (selected["total"], selected["same"]) == (None, 100_000)
    assert spending["delta"] == 20_000
    markup = response.get_data(as_text=True)
    assert "Tổng chi tháng này · Tháng 7 2026" in markup
    assert 'data-db-value="monthly-spent">100.000 ₫</strong>' in markup
    previous_month = client.get(f"/dashboard?budget_month_id={june_id}&lang=vi").get_data(as_text=True)
    assert "Tổng chi tháng này · Tháng 6 2026" in previous_month
    assert 'data-db-value="monthly-spent">300.000 ₫</strong>' in previous_month
    assert "Cùng kỳ từ ngày 1 đến ngày 10" in markup
    assert "Tăng 20.000 ₫ so với cùng kỳ tháng trước" in markup
    assert re.search(
        r'<a class="db-metric-comparison" href="#db-balance"[^>]*data-spending-change="up"[^>]*>\s*'
        r'<span><strong>Tăng 20\.000 ₫</strong> so với cùng kỳ tháng trước</span>',
        markup,
    )
    assert 'data-spending-change="up"' in markup
    sections = ["db-spending", "db-progress", "db-recent-title", "db-checkin-title", "db-balance"]
    positions = [markup.index(f'id="{section}"') for section in sections]
    assert positions == sorted(positions)
    assert 'id="db-donut"' not in markup
    assert b'id="db-donut"' in client.get(url + "&chart=breakdown").data
    assert 'role="switch"' not in markup
    assert "db-month-bar-same" in markup and "db-month-legend" in markup
    legacy = client.get(url + "&period=full").get_data(as_text=True)
    assert 'role="switch"' not in legacy and "db-month-bar-same" in legacy
    assert 'data-spending-change="up"' in legacy

    with app.app_context():
        dashboard_unexpected(user_id, june_id, "2026-06-06", 20_000)
    equal, _ = page(app, client, url)
    assert 'data-spending-change="neutral"' in equal.get_data(as_text=True)
    assert "Bằng cùng kỳ tháng trước" in equal.get_data(as_text=True)

    with app.app_context():
        dashboard_unexpected(user_id, june_id, "2026-06-07", 25_000)
    reduced, _ = page(app, client, url)
    assert 'data-spending-change="down"' in reduced.get_data(as_text=True)
    assert "Giảm 25.000 ₫ so với cùng kỳ tháng trước" in reduced.get_data(as_text=True)
    assert "<strong>Giảm 25.000 ₫</strong> so với cùng kỳ tháng trước" in reduced.get_data(as_text=True)

    with app.app_context():
        due_task = next(task for task in expenses.list_tasks(user_id, today, today))
        due_task_id = due_task.id
        due_task.raw_task.task_status = "PENDING"
        db.session.commit()
    incomplete, context = page(app, client, url)
    incomplete_markup = incomplete.get_data(as_text=True)
    assert incomplete_markup.count('data-spending-quality="provisional"') == 2
    assert incomplete_markup.count("Tạm tính: Giảm 25.000 ₫") == 2
    assert incomplete_markup.count("Tháng đang xem còn khoản chưa check-in.") == 2
    assert 'data-db-value="monthly-spent">100.000 ₫</strong>' in incomplete_markup
    spending = context["view"]["spending"]
    assert spending["delta"] is None
    assert spending["provisional_delta"] == -25_000
    assert spending["same_period"]["points"][-1]["same"] == 100_000
    assert spending["same_period"]["points"][-1]["comparison_status"] == "partial"

    with app.app_context():
        expenses.checkin_task(user_id, due_task_id, action="actual", amount_raw="30000", idempotency_key=uuid4().hex)
    response, context = page(app, client, url)
    assert context["view"]["spending"]["delta"] == 5_000
    assert context["view"]["spending"]["provisional_delta"] is None
    assert "Tăng 5.000 ₫ so với cùng kỳ tháng trước" in response.get_data(as_text=True)


def complete_comparison_month(user_id, key, purchases, *, unchecked=(), tracking_start=None, due_day=31):
    month = create_budget_month(user_id, key, 5_000_000, tracking_start)
    for name in ("Rent", "Electricity", "Water"):
        budgets.save_expense(user_id, month.id, dict(
            expense_name=name, category_name=name, priority="P0",
            allocation_frequency="MONTHLY", estimated_amount=100_000, due_day=due_day,
        ))
    plan = budgets.generate_budget_plans(user_id, month.id)[0]
    budgets.confirm_plan(user_id, month.id, plan.id)
    for task in expenses.ensure_tasks_for_month(user_id, month.id):
        if task.allocation.budget_expense.expense_name not in unchecked:
            expenses.checkin_task(user_id, task.id, action="no_expense")
    for day, amount in purchases:
        dashboard_unexpected(user_id, month.id, f"{key}-{day:02}", amount)
    return month


@pytest.mark.parametrize(("today", "prior", "selected", "comparison_day"), [
    (date(2026, 8, 1), "2026-06", "2026-07", 30),
    (date(2026, 4, 1), "2026-02", "2026-03", 28),
    (date(2024, 4, 1), "2024-02", "2024-03", 29),
], ids=["31-vs-30", "common-year", "leap-year"])
def test_dashboard_shorter_previous_month_uses_equal_days(
    app, client, setup, monkeypatch, today, prior, selected, comparison_day,
):
    monkeypatch.setattr(expenses, "today_vn", lambda: today)
    monkeypatch.setattr(presentation, "now_utc", lambda: datetime(today.year, today.month, today.day, 12))
    user_id = setup["user"]
    with app.app_context():
        complete_comparison_month(user_id, prior, [(comparison_day, 300_000)])
        month = complete_comparison_month(user_id, selected, [
            (comparison_day, 250_000), (comparison_day + 1, 150_000),
        ])
        month_id = month.id

    response, context = page(app, client, f"/dashboard?budget_month_id={month_id}&lang=en")
    view = context["view"]
    spending = view["spending"]
    older, current = spending["same_period"]["points"][-2:]
    assert spending["comparison_day"] == comparison_day
    assert spending["delta"] == -50_000
    assert (older["total"], older["same"]) == (300_000, 300_000)
    assert (current["total"], current["same"]) == (400_000, 250_000)
    assert view["spent"] == spending["trend"]["points"][-1]["observed"] == 400_000
    markup = response.get_data(as_text=True)
    assert f"Comparing days 1–{comparison_day} of each month" in markup
    assert 'data-db-delta="-50000"' in markup


def test_dashboard_balance_scroll_keeps_anchor_cutoff_and_skips_shorter_months(app, client, setup, monkeypatch):
    today = date(2026, 8, 1)
    monkeypatch.setattr(expenses, "today_vn", lambda: today)
    monkeypatch.setattr(presentation, "now_utc", lambda: datetime(2026, 8, 1, 12))
    user_id = setup["user"]
    with app.app_context():
        complete_comparison_month(user_id, "2026-01", [(30, 42_000), (31, 58_000)])
        complete_comparison_month(user_id, "2026-02", [(28, 150_000)])
        june = complete_comparison_month(user_id, "2026-06", [(30, 300_000)])
        july = complete_comparison_month(user_id, "2026-07", [(30, 250_000), (31, 150_000)])
        june_id, july_id = june.id, july.id
        late_task = next(task for task in expenses.list_tasks(user_id, date(2026, 7, 1), date(2026, 7, 31))
                         if task.payment_due_date == date(2026, 7, 31))
        late_task.raw_task.task_status = "PENDING"
        db.session.commit()

    url = f"/dashboard?budget_month_id={july_id}&lang=vi"
    _, context = page(app, client, url)
    view = context["view"]
    spanning = view["spending"]["same_period"]["points"]
    february, *_, current = spanning
    assert february["start"] == date(2026, 2, 1)
    assert (february["same"], february["total"], february["comparison_status"]) == (None, 150_000, "short_month")
    assert (current["same"], current["comparison_status"]) == (250_000, "complete")
    assert (current["total"], current["total_status"]) == (None, "incomplete")
    assert view["spending"]["delta"] == -50_000
    assert view["spending"]["provisional_delta"] is None
    assert view["spent"] == 400_000

    nav_response, nav_context = page(app, client, url + "&history_offset=1")
    fragment = f"/dashboard/balance-window?budget_month_id={july_id}&lang=vi&offset=1"
    ajax_response, ajax_context = page(app, client, fragment)
    assert ajax_context["chart"] == nav_context["view"]["spending"]["same_period"]
    assert "Cùng kỳ từ ngày 1 đến ngày 30" in nav_response.get_data(as_text=True)
    assert "Không đủ số ngày" in ajax_response.get_data(as_text=True)
    points = ajax_context["chart"]["points"]
    assert len(points) == 6
    assert (points[0]["start"], points[-1]["start"]) == (date(2026, 1, 1), date(2026, 6, 1))
    assert (points[0]["same"], points[0]["total"]) == (42_000, 100_000)
    assert points[1]["same"] is None
    assert points[-1]["same"] == 300_000

    with app.app_context():
        due_task = next(task for task in expenses.list_tasks(user_id, date(2026, 6, 1), date(2026, 6, 30))
                        if task.payment_due_date == date(2026, 6, 30))
        assert due_task.raw_task.allocation.plan.budget_month_id == june_id
        due_task.raw_task.task_status = "PENDING"
        db.session.commit()
    response, context = page(app, client, url)
    assert context["view"]["spending"]["delta"] is None
    assert context["view"]["spending"]["provisional_delta"] == -50_000
    markup = response.get_data(as_text=True)
    assert "Tháng trước còn khoản chưa check-in." in markup
    assert "Tháng đang xem còn khoản chưa check-in." not in markup
    assert "Thiếu dữ liệu cả tháng" in markup


@pytest.mark.parametrize(("prior_missing", "current_missing", "prior_amount", "current_amount", "expected", "vi", "en"), [
    (True, False, 120_000, 180_000, "previous", "Tạm tính: Tăng 60.000 ₫", "Provisional: Up 60,000 ₫"),
    (False, True, 180_000, 120_000, "selected", "Tạm tính: Giảm 60.000 ₫", "Provisional: Down 60,000 ₫"),
    (True, True, 120_000, 120_000, "both", "Tạm tính: Không thay đổi", "Provisional: No change"),
], ids=["previous", "selected", "both-no-change"])
def test_dashboard_provisional_difference_and_warnings_are_localized(
    app, client, setup, prior_missing, current_missing, prior_amount, current_amount, expected, vi, en,
):
    user_id = setup["user"]
    with app.app_context():
        complete_comparison_month(user_id, "2026-06", [(30, prior_amount)],
                                  unchecked=("Water",) if prior_missing else ())
        july = complete_comparison_month(user_id, "2026-07", [(30, current_amount)], due_day=30,
                                         unchecked=("Water",) if current_missing else ())
        month_id = july.id

    warnings = {
        "previous": ("Tháng trước còn khoản chưa check-in.", "Some check-ins are missing for the previous month."),
        "selected": ("Tháng đang xem còn khoản chưa check-in.", "Some check-ins are missing for the month being viewed."),
        "both": ("Cả hai tháng còn khoản chưa check-in.", "Some check-ins are missing for both months."),
    }
    for index, (locale, result) in enumerate((("vi", vi), ("en", en))):
        response, context = page(app, client, f"/dashboard?budget_month_id={month_id}&lang={locale}")
        spending = context["view"]["spending"]
        assert spending["delta"] is None
        assert spending["provisional_delta"] == current_amount - prior_amount
        assert spending["missing_checkins"] == expected
        markup = response.get_data(as_text=True)
        assert markup.count(result) == 2
        assert markup.count(warnings[expected][index]) == 2
        notice = ("Kết quả dựa trên chi tiêu đã ghi nhận và có thể thay đổi.",
                  "This result is based on recorded spending and may change.")[index]
        assert markup.count(notice) == 2
        assert markup.count("db-month-bar-partial") == prior_missing + current_missing


@pytest.mark.parametrize("prior_state", ["absent", "unchecked-zero", "confirmed-zero"])
def test_dashboard_distinguishes_confirmed_zero_from_unknown(app, client, setup, prior_state):
    user_id = setup["user"]
    with app.app_context():
        if prior_state != "absent":
            complete_comparison_month(user_id, "2026-06", [],
                                      unchecked=("Water",) if prior_state == "unchecked-zero" else ())
        july = complete_comparison_month(user_id, "2026-07", [(30, 200_000)], due_day=30, unchecked=("Water",))
        month_id = july.id

    url = f"/dashboard?budget_month_id={month_id}&lang=en"
    response, context = page(app, client, url)
    markup = response.get_data(as_text=True)
    spending = context["view"]["spending"]
    previous = spending["same_period"]["points"][-2]
    assert spending["delta"] is None
    if prior_state == "confirmed-zero":
        assert (previous["same"], previous["comparison_status"]) == (0, "complete")
        assert 'data-same-period="0"' in markup
        assert "Provisional: Up 200,000 ₫" in markup
        assert spending["provisional_delta"] == 200_000
    else:
        assert previous["same"] is None
        assert spending["provisional_delta"] is None
        assert markup.count("Insufficient data to calculate spending changes") == 2
        assert "Some check-ins are missing for" not in markup


@pytest.mark.parametrize("coverage", ["no-schedule", "late-start", "late-and-unchecked"])
def test_dashboard_tracking_gap_prevents_provisional_comparison(app, client, setup, coverage):
    user_id = setup["user"]
    with app.app_context():
        if coverage == "no-schedule":
            june = create_budget_month(user_id, "2026-06", 5_000_000)
            dashboard_unexpected(user_id, june.id, "2026-06-30", 100_000)
        else:
            complete_comparison_month(user_id, "2026-06", [(30, 100_000)], tracking_start=date(2026, 6, 5),
                                      unchecked=("Water",) if coverage == "late-and-unchecked" else ())
        july = complete_comparison_month(user_id, "2026-07", [(30, 250_000)], due_day=30, unchecked=("Water",))
        month_id = july.id

    response, context = page(app, client, f"/dashboard?budget_month_id={month_id}&lang=vi")
    spending = context["view"]["spending"]
    previous = spending["same_period"]["points"][-2]
    assert (previous["same"], previous["comparison_status"], previous["tracking_gap"]) == (100_000, "partial", True)
    assert spending["delta"] is spending["provisional_delta"] is None
    markup = response.get_data(as_text=True)
    assert markup.count("Chưa đủ dữ liệu để tính biến động") == 2
    assert "Dữ liệu theo dõi chưa đầy đủ." in markup
    assert "còn khoản chưa check-in." not in markup


def test_dashboard_trend_scroll_uses_three_owned_calendar_months(app, client, setup):
    with app.app_context():
        owner = setup["user"]
        may = create_budget_month(owner, "2026-05", 100_000)
        september = create_budget_month(owner, "2026-09", 100_000)
        foreign = create_budget_month(setup["other"], "2026-04", 100_000)
        foreign_id = foreign.id
        dashboard_unexpected(owner, may.id, "2026-05-10", 15_000)
        dashboard_unexpected(owner, september.id, "2026-09-10", 38_000)
        dashboard_unexpected(setup["other"], foreign_id, "2026-04-10", 96_000)

    def months(markup):
        return re.findall(r'data-month="([^"]+)"', markup)

    url = f"/dashboard?lang=vi&budget_month_id={setup['later']}"
    response, context = page(app, client, url)
    assert [point["start"].month for point in context["view"]["spending"]["trend"]["points"]] == [9, 10, 11]
    assert 'type="range" min="0" max="4" value="4"' in response.get_data(as_text=True)
    assert b"aria-controls=\"db-trend-plot\"" not in client.get(url + "&chart=breakdown").data

    fragment = f"/dashboard/trend?lang=vi&budget_month_id={setup['later']}"
    response = client.get(fragment + "&offset=1")
    assert response.status_code == 200
    markup = response.get_data(as_text=True)
    assert months(markup) == ["2026-08-01", "2026-09-01", "2026-10-01"]
    assert 'data-total="38000"' in markup and "Chưa đủ dữ liệu" in markup

    oldest = client.get(fragment + "&offset=999999").get_data(as_text=True)
    assert months(oldest) == ["2026-05-01", "2026-06-01", "2026-07-01"]
    assert 'data-total="15000"' in oldest and "96000" not in oldest
    latest = client.get(fragment + "&offset=-3").get_data(as_text=True)
    assert months(latest) == ["2026-09-01", "2026-10-01", "2026-11-01"]
    assert client.get(f"/dashboard/trend?budget_month_id={foreign_id}").status_code == 404


def test_dashboard_balance_scroll_uses_six_calendar_months_and_preserves_coverage(app, client, setup):
    with app.app_context():
        january = create_budget_month(setup["user"], "2026-01", 0)
        january_id = january.id
        foreign = create_budget_month(setup["other"], "2025-12", 0)
        foreign_id = foreign.id
        dashboard_unexpected(setup["other"], foreign.id, "2025-12-23", 51_234)
        tasks = schedule(setup)
        for task in tasks:
            expenses.checkin_task(setup["user"], task.id, action="no_expense")
        dashboard_unexpected(setup["user"], setup["month"], "2026-10-20", 200_000)

    january_url = f"/dashboard?budget_month_id={january_id}"
    _, context = page(app, client, january_url)
    assert [point["start"] for point in context["view"]["spending"]["trend"]["points"]] == [
        date(2025, 11, 1), date(2025, 12, 1), date(2026, 1, 1),
    ]
    assert context["view"]["spending"]["older_offset"] is None
    assert context["view"]["spending"]["same_period"]["points"][-2]["same"] is None

    url = f"/dashboard?budget_month_id={setup['later']}&lang=vi"
    response, context = page(app, client, url)
    assert b'aria-controls="db-balance-plot"' in response.data
    assert re.search(rb'data-history-older[^>]*href=', response.data)
    assert re.search(rb'data-history-newer[^>]*aria-disabled="true"', response.data)
    remaining = context["view"]["spending"]
    assert remaining["trend"]["points"][-2]["observed"] == 200_000
    october = remaining["same_period"]["points"][-2]
    assert october["total"] is october["same"] is None
    assert october["comparison_status"] == "incomplete"
    response, context = page(app, client, url + "&history_page=9999")
    history = context["view"]["spending"]
    assert history["history_offset"] == history["history_max_offset"] == 5
    assert (history["first_month"], history["last_month"]) == (date(2026, 1, 1), date(2026, 6, 1))
    assert re.search(rb'data-history-newer[^>]*href=', response.data)
    assert re.search(rb'data-history-older[^>]*aria-disabled="true"', response.data)
    assert b"51234" not in response.data and b"51.234" not in response.data

    fragment = f"/dashboard/balance-window?lang=vi&budget_month_id={setup['later']}&offset=1"
    same = client.get(fragment).get_data(as_text=True)
    assert re.findall(r'data-month="([^"]+)"', same) == [
        f"2026-{number:02d}-01" for number in range(5, 11)
    ]
    assert "data-same-period=" in same and "Dữ liệu theo dõi chưa đầy đủ." in same
    assert client.get(fragment + "&period=full").get_data(as_text=True) == same
    assert client.get(f"/dashboard/balance-window?budget_month_id={foreign_id}").status_code == 404


def test_dashboard_day_progress_links_to_the_matching_expense_checkin(app, client, setup):
    with app.app_context():
        tasks = schedule(setup)
        task = next(task for task in tasks if task.allocation.budget_expense.expense_name == "Food")
        task_id, day = task.id, task.assigned_date
    url = f"/dashboard?budget_month_id={setup['month']}&progress=day&date={day}"
    response, context = page(app, client, url)
    assert context["view"]["progress_day"] == day
    assert any(row["id"] == task_id and row["pending"] for row in context["view"]["daily_progress"])
    assert f"#checkin{task_id}".encode() in response.data
    expense_url = f"/expenses?budget_month_id={setup['month']}&view=day&date={day}"
    assert f'id="checkin{task_id}"'.encode() in client.get(expense_url).data


def test_dashboard_day_goal_divides_start_of_day_balance_and_keeps_period_spending(app, client, setup):
    with app.app_context():
        task = next(
            task for task in schedule(setup)
            if task.allocation.budget_expense.expense_name == "Entertainment"
        )
        task_id = task.id
        monthly_budget = task.allocation.allocated_amount
        for day, amount in (("2026-10-18", 60_000), ("2026-10-21", 15_000), ("2026-10-21", 5_000)):
            expenses.checkin_task(
                setup["user"], task_id, action="actual", amount_raw=str(amount),
                expense_date_raw=day, idempotency_key=uuid4().hex,
            )
        dashboard_unexpected(setup["user"], setup["month"], "2026-10-20", 12_000)

    url = f"/dashboard?budget_month_id={setup['month']}&progress=day&lang=vi"
    for day, goal in (
        ("2026-10-15", monthly_budget // 17),
        ("2026-10-21", (monthly_budget - 60_000) // 11),
        ("2026-10-31", monthly_budget - 80_000),
    ):
        response, context = page(app, client, url + f"&date={day}")
        row = next(row for row in context["view"]["daily_progress"] if row["id"] == task_id)
        assert row["spent"] == 80_000
        assert row["daily_goal"] == goal
        label = f'Mục tiêu ngày <strong>{goal:,}'.replace(",", ".")
        assert f'{label} ₫</strong>' in response.get_data(as_text=True)


def test_dashboard_day_goal_carries_prior_spending_across_daily_tasks(app, setup):
    with app.app_context():
        first, second, third, *_ = [
            task for task in schedule(setup)
            if task.allocation.budget_expense.expense_name == "Food"
        ]
        monthly_budget = first.allocation.allocated_amount
        actual(setup, first, "10000")
        actual(setup, second, str(monthly_budget))

        view = services.build_dashboard(setup["user"], setup["month"], progress_day=second.assigned_date)
        row = next(row for row in view["daily_progress"] if row["id"] == second.id)
        assert row["spent"] == monthly_budget
        assert row["daily_goal"] == (monthly_budget - 10_000) // 16

        view = services.build_dashboard(setup["user"], setup["month"], progress_day=third.assigned_date)
        row = next(row for row in view["daily_progress"] if row["id"] == third.id)
        assert row["daily_goal"] == 0


def test_dashboard_month_switch_preserves_day_tab_and_uses_the_new_month_date(app, client, setup):
    url = f"/dashboard?budget_month_id={setup['month']}&progress=day&date=2026-10-18&chart=breakdown"
    response, _ = page(app, client, url)
    switcher = response.get_data(as_text=True).split('class="ws-month-switcher mb-3">', 1)[1].split("</form>", 1)[0]
    assert '<input type="hidden" name="progress" value="day">' in switcher
    assert '<input type="hidden" name="chart" value="breakdown">' in switcher
    assert 'name="date"' not in switcher

    _, context = page(app, client, f"/dashboard?budget_month_id={setup['later']}&progress=day&chart=breakdown")
    assert context["progress_tab"] == "day"
    assert context["view"]["progress_day"] == date(2026, 11, 3)


def test_bigint_dashboard_totals_and_chart_shares_remain_exact(app, setup):
    from app.modules.budgets.rules import MAX_VND
    with app.app_context():
        month = budgets.get_month(setup["user"], setup["month"])
        month.available_vnd = MAX_VND
        db.session.commit()
        plans = budgets.generate_budget_plans(setup["user"], setup["month"])
        setup = setup | {"plan": plans[1].id}
        tasks = schedule(setup)
        actual(setup, tasks[0], str(MAX_VND))
        view = services.build_dashboard(setup["user"], setup["month"])
        assert view["spent"] == MAX_VND and view["saved_total"] == MAX_VND
        assert view["planned"] + view["savings"] == MAX_VND
        assert all(type(view[key]) is int for key in ("spent", "planned", "savings", "saved_total", "available"))
        assert sum(row["share"] for row in view["breakdown"]) == 1000


def test_workspace_login_csrf_budget_confirmation_schedule_and_dashboard_refresh(app, client, setup):
    app.config["WTF_CSRF_ENABLED"] = True
    with client.session_transaction() as session:
        session.clear()
    token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', client.get("/login").get_data(as_text=True)).group(1)
    assert client.post("/login", data={"email": "workspace@example.com", "password": "test-password", "csrf_token": token}).status_code == 302
    root = f"/budget/{setup['month']}"
    token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', client.get(root).get_data(as_text=True)).group(1)
    assert client.post(f"{root}/plans/{setup['plan']}/confirm", data={"csrf_token": token}).status_code == 302
    assert client.post(f"/expenses/months/{setup['month']}/schedule", data={"csrf_token": token}).status_code == 302
    with app.app_context():
        food_id = next(t.id for t in expenses.list_tasks(setup["user"], date(2026, 10, 1), date(2026, 10, 31)) if t.title == "Food")
    assert client.post(f"/expenses/tasks/{food_id}/checkin", data={"action": "actual", "amount": "321", "idempotency_key": uuid4().hex, "csrf_token": token}).status_code == 302
    _, context = page(app, client, f"/dashboard?budget_month_id={setup['month']}")
    assert context["view"]["spent"] == 321
    assert client.get(f"/recommendations?budget_month_id={setup['month']}").status_code == 200


def test_live_assets_never_activate_browser_financial_persistence():
    from pathlib import Path
    for name in ("workspace.js", "dashboard.js"):
        source = Path("app/static/js", name).read_text(encoding="utf-8")
        assert "localStorage" not in source and "sessionStorage" not in source and "defaultPlan" not in source
    assert not Path("app/ui_demo.py").exists()


def test_invalid_confirmed_snapshot_does_not_present_saved_savings_as_unallocated_cash(app, client, setup):
    with app.app_context():
        month = create_budget_month(setup["user"], "2026-09", 1000, planning_unit=1)
        # Legacy/incomplete imported state, never produced by Budget confirmation.
        db.session.add(BudgetPlan(budget_month_id=month.id, plan_type="MANUAL", status="CONFIRMED", planned_savings=1000))
        db.session.commit()
        month_id = month.id
        view = services.build_dashboard(setup["user"], month.id)
        assert view["schedule_state"].code == "NO_ALLOCATIONS"
        assert view["savings"] == 1000
        assert view["saved_total"] is view["unallocated"] is view["remaining"] is None
    for locale, message in (("vi", "Không thể xác định tiền chưa phân bổ."),
                            ("en", "Unable to determine unallocated funds.")):
        response, _ = page(app, client, f"/dashboard?budget_month_id={month_id}&lang={locale}")
        markup = response.get_data(as_text=True)
        assert message in markup and 'data-db-funding-notice="unknown"' in markup
        assert 'data-db-funding-notice="unallocated"' not in markup
        assert WorkspaceLinks(markup).funding_link is None
