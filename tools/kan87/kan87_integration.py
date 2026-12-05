"""The existing Expense integration cases and additional History checks."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from re import search
from threading import Event
from unittest.mock import patch
from urllib.parse import urlsplit

from flask import request
from playwright.sync_api import expect

from app.extensions import db
from app.models import AssignedExpenseTask, ExpenseRecord, User
from app.modules.budget_periods.services import create_budget_month
from app.modules.budgets import services as budgets
from app.modules.expenses import services as expenses

from kan87_browser import BILLS, OTHER


def food_plan(user_id, month_text, food_vnd):
    month = create_budget_month(user_id, month_text, food_vnd + 360_000)
    for name in ("Rent", "Electricity", "Water"):
        budgets.save_expense(user_id, month.id, {
            "expense_name": name, "category_name": "Bills", "estimated_amount": 120_000,
            "priority": "P0", "allocation_frequency": "MONTHLY",
        })
    budgets.save_expense(user_id, month.id, {
        "expense_name": "Food", "category_name": "Groceries",
        "minimum_amount": food_vnd, "priority": "P1", "allocation_frequency": "DAILY",
    })
    plan = budgets.generate_budget_plans(user_id, month.id)[0]
    return month.id, plan.id


def task_ids(user_id, month_id, plan_id):
    plan = budgets.get_plan(user_id, month_id, plan_id)
    allocation = next(row for row in plan.allocations if row.budget_expense.expense_name == "Food")
    return sorted(allocation.tasks, key=lambda task: task.assigned_date)


def post_rendered_form(run, page, form, **updates):
    fields = dict(form.evaluate("(form) => [...new FormData(form).entries()]"))
    assert fields.get("csrf_token")
    fields.update(updates)
    return page.request.post(run.base + form.get_attribute("action"), form=fields, max_redirects=0)


def check_in(run, page, month, task, action, amount="90000"):
    day = task.assigned_date.isoformat()
    run.open(page, f"/expenses?budget_month_id={month}&view=day&date={day}&lang=en")
    form = page.locator(f'form[action="/expenses/tasks/{task.id}/checkin"]')
    response = post_rendered_form(run, page, form, action=action, amount=amount, expense_date=day)
    assert response.status == 302, response.status


def dashboard_spent(run, page, month, expected):
    run.open(page, f"/dashboard?budget_month_id={month}&lang=en")
    expect(page.locator('[data-db-value="spent"]')).to_have_text(f"{expected:,} ₫")


def confirmation_and_history(run, page, user_id, month, plan_id):
    with run.case("TC-INT-IT01", page, "Confirm generated 30 Food tasks totaling 3,000,000 VND. Check-in recorded 90,000 VND on Day 1 and a confirmed zero on Day 2. Dashboard showed the purchase once and withheld remaining while coverage was incomplete.", True,
                  method="Chrome, rendered form POSTs and SQLite inspection"):
        run.open(page, f"/budget/{month}/plans/{plan_id}?lang=en")
        confirm = page.locator(f'form[action="/budget/{month}/plans/{plan_id}/confirm"]')
        assert post_rendered_form(run, page, confirm).status == 302
        with run.app.app_context():
            tasks = task_ids(user_id, month, plan_id)
            assert len(tasks) == 30
            assert sum(task.original_limit for task in tasks) == 3_000_000
            assert all(task.original_limit == task.current_limit for task in tasks)
        check_in(run, page, month, tasks[0], "actual")
        check_in(run, page, month, tasks[1], "no_expense")
        with run.app.app_context():
            first, second = [db.session.get(AssignedExpenseTask, task.id) for task in tasks[:2]]
            assert first.task_status == "RECORDED" and [record.amount for record in first.records] == [90_000]
            assert second.task_status == "NO_EXPENSE" and not second.records
        dashboard_spent(run, page, month, 90_000)
        expect(page.locator('[data-db-value="planned"]')).to_have_text("3,360,000 ₫")
        expect(page.locator('[data-db-value="remaining"]')).to_have_text("Unknown")
        expect(page.locator('[data-db-value="savings"]')).to_have_text("0 ₫")

    history = "/expenses/history?start=2026-11-01&end=2026-11-30&lang=en"
    with run.app.app_context():
        tasks = task_ids(user_id, month, plan_id)
    task, _, fresh = tasks[:3]
    with run.case("TC-INT-IT05", page, "A 100,000 VND check-in appeared immediately. Editing through the rendered History form changed Dashboard to 150,000 VND. Deleting that record returned the total to zero.", True,
                  method="Chrome, rendered form POSTs and SQLite inspection"):
        with run.app.app_context():
            prior, = db.session.get(AssignedExpenseTask, task.id).records
            prior_id = prior.id
        run.open(page, history)
        form = page.locator(f'form[action="/expenses/records/{prior_id}/delete"]')
        assert post_rendered_form(run, page, form).status == 302
        check_in(run, page, month, fresh, "actual", "100000")
        dashboard_spent(run, page, month, 100_000)
        with run.app.app_context():
            row, = db.session.get(AssignedExpenseTask, fresh.id).records
            record_id = row.id
        run.open(page, history)
        form = page.locator(f'form[action="/expenses/records/{record_id}/edit"]')
        assert post_rendered_form(run, page, form, amount="150000").status == 302
        dashboard_spent(run, page, month, 150_000)
        run.open(page, history)
        form = page.locator(f'form[action="/expenses/records/{record_id}/delete"]')
        assert post_rendered_form(run, page, form).status == 302
        dashboard_spent(run, page, month, 0)
        with run.app.app_context():
            assert db.session.get(ExpenseRecord, record_id) is None
            assert db.session.get(AssignedExpenseTask, fresh.id).task_status == "PENDING"

    check_in(run, page, month, fresh, "actual", "35000")
    with run.app.app_context():
        planned_record, = db.session.get(AssignedExpenseTask, fresh.id).records
        planned_id = planned_record.id
        unexpected = expenses.create_unexpected_record(user_id, {
            "budget_month_id": month, "title": "Fixture first aid", "category": "Health",
            "priority": "P0", "amount": "120000", "expense_date": "2026-11-09",
            "idempotency_key": "kan87-filter-fixture",
        })
        foreign_record_id = unexpected.raw_record.id
    with run.case("TC-UC19-UI06", page, "Keyword, Health category and Unexpected type filtered to one record and 120,000 VND. Reset restored both records and 155,000 VND. The database snapshot stayed identical.", True):
        before = run.snapshot()
        run.open(page, history)
        page.locator("#q").fill("first aid")
        page.get_by_role("button", name="Filter", exact=True).click()
        expect(page.locator(f"#record-row-{planned_id}")).to_have_count(0)
        page.locator("#category_id").select_option(label="Health")
        page.locator("#record_type").select_option("UNEXPECTED")
        page.get_by_role("button", name="Filter", exact=True).click()
        expect(page.get_by_text("Filtered total: 120.000 ₫", exact=True)).to_be_visible()
        expect(page.locator(f"#record-row-{foreign_record_id}")).to_contain_text("Fixture first aid")
        page.get_by_role("link", name="Reset", exact=True).click()
        expect(page.locator(f"#record-row-{planned_id}")).to_be_visible()
        expect(page.get_by_text("Total: 155.000 ₫", exact=True)).to_be_visible()
        assert run.snapshot() == before
    with run.case("KAN87-X11", page, "The rendered History edit form used Vietnamese heading, title label and delete action under VI, then the corresponding English text under EN.", f"#editRecord{foreign_record_id} .modal-content",
                  method="Chrome DOM inspection"):
        for language, heading, title, delete in (
            ("en", "Edit transaction", "Transaction title", "Delete transaction"),
            ("vi", "Sửa giao dịch", "Tên giao dịch", "Xóa giao dịch"),
        ):
            run.open(page, history.replace("lang=en", f"lang={language}"))
            modal = page.locator(f"#editRecord{foreign_record_id}")
            actual = [modal.locator("h2").inner_text(),
                      modal.locator(f'label[for="record-title-{foreign_record_id}"]').inner_text(),
                      modal.locator('form[action$="/delete"] button').inner_text()]
            assert actual == [heading, title, delete], f"{language.upper()} History edit labels were {actual}."
    with run.case("KAN87-X12", page, "Day, Month and Year switches opened in both EN and VI with the selected language and date context.",
                  method="Chrome navigation"):
        for language, labels in (("en", ("Day", "Month", "Year")), ("vi", ("Ngày", "Tháng", "Năm"))):
            run.open(page, f"/expenses?budget_month_id={month}&view=day&date=2026-11-05&lang={language}")
            for view, label in zip(("day", "month", "year"), labels):
                link = page.get_by_role("link", name=label, exact=True)
                expect(link).to_be_visible()
                link.click()
                assert f"view={view}" in page.url
                expect(page.locator("html")).to_have_attribute("lang", language)
    return tasks, foreign_record_id


def ownership(run, month_id, task, record_id):
    with run.page() as page:
        run.login(page, OTHER)
        with run.case("TC-INT-IT03", page, "The other account received 404 for the foreign Expense plan, check-in, edit and delete. Every database row matched the pre-request snapshot.",
                      method="Chrome session, authenticated Flask HTTP and SQLite inspection"):
            before = run.snapshot()
            response = run.open(page, f"/expenses?budget_month_id={month_id}&view=month")
            assert response.status == 404
            run.open(page, "/account")
            token = page.locator("#logout-csrf-token").input_value()
            paths = (f"/expenses/tasks/{task.id}/checkin",
                     f"/expenses/records/{record_id}/edit", f"/expenses/records/{record_id}/delete")
            for path in paths:
                response = page.request.post(run.base + path, max_redirects=0, form={
                    "csrf_token": token, "action": "no_expense",
                })
                assert response.status == 404, (path.rsplit("/", 1)[1], response.status)
            assert run.snapshot() == before


def overlapping_checkins(run, page, user_id, task):
    with run.case("TC-INT-IT02", page, "Both lock orders returned one HTTP 302 and one 409 and preserved the winner's committed state. A fresh Actual submission after confirmed No Expense still succeeded.",
                  method="Two authenticated Flask clients, ordered lock overlap and SQLite inspection"):
        outcomes = []
        for winner_first, target in zip(("no_expense", "actual"), task):
            ready = Event()
            committed = Event()
            write_month = expenses._write_month

            @contextmanager
            def coordinated(user, month):
                is_first = request.form["action"] == winner_first
                if is_first:
                    assert ready.wait(10), "Competing request did not reach the write boundary"
                else:
                    ready.set()
                    assert committed.wait(10), "First request did not commit"
                try:
                    with write_month(user, month) as period:
                        yield period
                finally:
                    if is_first:
                        committed.set()

            clients = [run.app.test_client(), run.app.test_client()]
            tokens = []
            for client in clients:
                with client.session_transaction() as session:
                    session["user_id"] = str(user_id)
                html = client.get("/account").get_data(as_text=True)
                token = search(r'id="logout-csrf-token" name="csrf_token" type="hidden" value="([^"]+)"', html)
                assert token, "Rendered logout CSRF field was absent"
                tokens.append(token[1])

            def submit(index, action):
                result = clients[index].post(f"/expenses/tasks/{target.id}/checkin", data={
                    "csrf_token": tokens[index], "action": action, "amount": "90000",
                    "expense_date": target.assigned_date.isoformat(), "idempotency_key": f"kan87-concurrent-{target.id}-{index}",
                })
                return result.status_code

            with patch.object(expenses, "_write_month", coordinated):
                with ThreadPoolExecutor(max_workers=2) as pool:
                    first = pool.submit(submit, 0, "no_expense")
                    second = pool.submit(submit, 1, "actual")
                    statuses = [first.result(), second.result()]
            with run.app.app_context():
                row = db.session.get(AssignedExpenseTask, target.id)
                amounts = [record.amount for record in row.records]
                assert row.task_status != "NO_EXPENSE" or not amounts
                outcomes.append((winner_first, statuses, row.task_status, amounts))
        for winner_first, statuses, state, amounts in outcomes:
            expected = ([302, 409], "NO_EXPENSE", []) if winner_first == "no_expense" else ([409, 302], "RECORDED", [90_000])
            assert (statuses, state, amounts) == expected, f"Observed order, HTTP [No Expense, Actual], final task and amounts: {outcomes}."
        with run.app.app_context():
            month = db.session.get(AssignedExpenseTask, task[0].id).allocation.plan.budget_month_id
        check_in(run, page, month, task[0], "actual")
        with run.app.app_context():
            row = db.session.get(AssignedExpenseTask, task[0].id)
            assert row.task_status == "RECORDED" and [record.amount for record in row.records] == [90_000]


def run_cross_module(run):
    with run.app.app_context():
        user_id = db.session.scalar(db.select(User.id).where(User.email == BILLS))
        month, plan = food_plan(user_id, "2026-11", 3_000_000)
        rounding_month, rounding_plan = food_plan(user_id, "2026-09", 1_000_000)
    with run.page() as page:
        run.login(page, BILLS)
        tasks, record = confirmation_and_history(run, page, user_id, month, plan)
        with run.case("TC-INT-IT04", page, "30 scheduled daily tasks split 1,000,000 VND exactly, with two integer limit values and no rounding loss.",
                      method="Authenticated budget-confirm form and SQLite inspection"):
            run.open(page, f"/budget/{rounding_month}/plans/{rounding_plan}?lang=en")
            form = page.locator(f'form[action="/budget/{rounding_month}/plans/{rounding_plan}/confirm"]')
            assert post_rendered_form(run, page, form).status == 302
            with run.app.app_context():
                limits = [task.original_limit for task in task_ids(user_id, rounding_month, rounding_plan)]
                assert len(limits) == 30 and sum(limits) == 1_000_000 and len(set(limits)) == 2
                assert all(type(limit) is int for limit in limits)
        overlapping_checkins(run, page, user_id, tasks[3:5])
    ownership(run, month, tasks[0], record)


def check_modal_activation(run, month):
    from kan87_browser import BrowserDependencyUnavailable

    with run.page() as page:
        run.login(page)
        with run.case("KAN87-X13", page, "Clicking the native History action opened its edit dialog.", True,
                      method="Chrome interaction"):
            run.open(page, f"/expenses/history?budget_month_id={month}&start=2026-11-01&end=2026-11-30&lang=en")
            page.get_by_role("button", name="Edit / Delete", exact=True).click()
            if page.evaluate("typeof window.bootstrap?.Modal") != "function":
                raise BrowserDependencyUnavailable("History action was clickable. Bootstrap Modal from the CDN was unavailable in the loopback-only run, so dialog activation could not be verified.")
            expect(page.locator(".modal.show")).to_be_visible()


def verify_original_schedule(run):
    with run.app.app_context():
        user_id = db.session.scalar(db.select(User.id).where(User.email == BILLS))
        month, plan = food_plan(user_id, "2026-11", 2_700_000)
        budgets.confirm_plan(user_id, month, plan)
        expenses.ensure_tasks_for_month(user_id, month)
        first, second, *_ = task_ids(user_id, month, plan)
        original = first.original_limit
        assert original == 90_000
        first.current_limit += 10_000
        second.current_limit -= 10_000
        db.session.commit()
    with run.page() as page:
        run.login(page, BILLS)
        with run.case("BP-28", page, "Original Day, Week and Month opened in Chrome. After a balanced synthetic fixture adjustment, original Day still showed 90,000 VND while active Expense Planning showed 100,000 VND. Both allocation sums stayed exact.", True):
            before = run.snapshot()
            run.open(page, f"/budget/{month}/plans/{plan}?lang=en")
            page.locator(f'a[href^="/budget/{month}/schedule"]').first.click()
            nav = page.get_by_role("navigation", name="Original spending schedule")
            for view in ("Day", "Week", "Month"):
                nav.get_by_role("link", name=view, exact=True).click()
                assert f"view={view.lower()}" in page.url
                expect(page.get_by_role("heading", name="Original spending schedule")).to_be_visible()
            run.open(page, f"/budget/{month}/schedule?view=day&date=2026-11-01&lang=en")
            original_food = page.locator(".bp-line").filter(has=page.get_by_text("Food", exact=True))
            expect(original_food).to_contain_text("90,000 VND")
            run.open(page, f"/expenses?budget_month_id={month}&view=day&date=2026-11-01&lang=en")
            current_food = page.locator(".schedule-row").filter(has=page.get_by_text("Food", exact=True))
            expect(current_food).to_contain_text("100.000 ₫")
            assert run.snapshot() == before
            with run.app.app_context():
                tasks = task_ids(user_id, month, plan)
                assert sum(task.current_limit for task in tasks) == sum(task.original_limit for task in tasks) == 2_700_000
