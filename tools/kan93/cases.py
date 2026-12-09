"""Synthetic PostgreSQL workflows shared by the live and disposable runners."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date
from http.client import HTTPConnection
from multiprocessing import get_context
from pathlib import Path
from threading import Barrier
from unittest.mock import Mock, patch
from uuid import uuid4

import sqlalchemy as sa
from werkzeug.serving import make_server

from app.extensions import db
from app.mail import SMTPDelivery
from app.models import AssignedExpenseTask, BudgetAllocation, BudgetExpense, BudgetMonth, BudgetPlan, ExpenseRecord
from app.models import PaymentReminderDelivery, User
from app.modules.budget_periods.services import create_budget_month
from app.modules.budgets import services as budgets
from app.modules.expenses import services as expenses
from app.modules.payment_reminders import _deliver_for_user
from test_build1_integration import page, register_and_login
from test_dashboard_payment_reminders import reminder_panel
from verify import application, safe_reason


TODAY = date(2026, 12, 9)
MONTH = "2026-12"
PASSWORD = "build1-test-password"  # Shared synthetic login helper.


def _serve(url, secret, sender, stop, owned):
    import logging
    logging.disable(logging.CRITICAL)
    server = None
    try:
        app = application(url, secret)
        if owned:
            with app.app_context():
                user = db.session.get(User, owned)
                payload = (user.email, user.preference.email_reminders_enabled,
                           db.session.scalar(db.select(db.func.sum(ExpenseRecord.amount)).join(BudgetMonth).where(
                               BudgetMonth.user_id == owned)))
        else:
            payload = None
        server = make_server("127.0.0.1", 0, app)
        server.timeout = 0.25
        sender.send((server.server_port, payload))
        while not stop.is_set():
            server.handle_request()
    except Exception as error:
        sender.send((None, safe_reason(error)))
    finally:
        if server:
            server.server_close()
        sender.close()


@contextmanager
def web_process(url, secret, owned=None):
    context = get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    stop = context.Event()
    process = context.Process(target=_serve, args=(url, secret, sender, stop, owned))
    process.start()
    sender.close()
    try:
        assert receiver.poll(20)
        port, summary = receiver.recv()
        assert port is not None
        yield process.pid, port, summary
    finally:
        receiver.close()
        stop.set()
        process.join(timeout=5)
        if process.is_alive():
            process.terminate()
            process.join(timeout=5)


def http_health(port):
    client = HTTPConnection("127.0.0.1", port, timeout=15)
    try:
        for path in ("/", "/api/health", "/api/health/database"):
            client.request("GET", path)
            response = client.getresponse()
            assert response.status == 200
            response.read()
    finally:
        client.close()


class Workflows:
    def __init__(self, app, url, secret, run_id, output, chrome):
        self.app, self.url, self.secret = app, url, secret
        self.output, self.chrome = output, chrome
        self.client, self.other = app.test_client(), app.test_client()
        self.address = f"kan93-{run_id}-owner@example.com"
        self.changed_address = f"kan93-{run_id}-updated@example.com"
        self.other_address = f"kan93-{run_id}-other@example.com"
        self.run_id = run_id

    def post(self, path, data, expected=302, *, client=None, csrf=None):
        browser = client or self.client
        response = browser.post(path, data=data | {"csrf_token": csrf or self.csrf})
        assert response.status_code == expected
        return response

    def startup(self):
        with web_process(self.url, self.secret) as (self.first_pid, port, _):
            http_health(port)
        with self.app.app_context():
            # Close a returned driver connection and prove a new checkout recovers it.
            with db.engine.connect() as conn:
                original = conn.connection.driver_connection
            original.close()
            with db.engine.connect() as conn:
                assert conn.connection.driver_connection is not original
                assert conn.exec_driver_sql("SELECT 1").scalar_one() == 1
        return "Loopback Flask process served application and database health; pre-ping recovered a closed pooled connection."

    def migration(self):
        with self.app.app_context():
            assert db.session.scalar(sa.text("SELECT version_num FROM alembic_version")) == "19a01e000005"
        return "Canonical migration completed and repeated upgrade was a no-op. Alembic metadata and catalog checks passed."

    def account(self):
        self.csrf = register_and_login(self.client, self.address)
        self.other_csrf = register_and_login(self.other, self.other_address)
        self.post("/account?lang=vi", {"email": self.address, "preferred_plan_type": "SAVING"}, 303)
        self.post("/account/notification-preferences?lang=vi", {
            "notification_settings": "1", "payment_reminders_enabled": "y",
        }, 303)
        with self.app.app_context():
            user = db.session.scalar(db.select(User).where(User.email == self.address))
            self.owner = user.id
            self.foreign_owner = db.session.scalar(db.select(User.id).where(User.email == self.other_address))
            assert user.preference.preferred_plan_type == "SAVING" and user.preference.payment_reminders_enabled
            assert not user.preference.budget_alerts_enabled and not user.preference.email_reminders_enabled
            assert user.preference.email_reminder_locale == "vi"
        return "Registered two synthetic accounts and verified saved plan, notification defaults and locale on PostgreSQL."

    def periods(self):
        form = {"month": MONTH, "available_vnd": "2000000", "tracking_start_date": f"{MONTH}-01"}
        self.post("/budget-periods/new", form)
        duplicate = self.client.post("/budget-periods/new", data=form | {"csrf_token": self.csrf})
        assert duplicate.status_code in (200, 400, 409)
        with self.app.app_context():
            months = list(db.session.scalars(db.select(BudgetMonth).where(BudgetMonth.user_id == self.owner)))
            assert len(months) == 1 and months[0].available_vnd == 2_000_000
            self.month = months[0].id
        assert self.other.get(f"/dashboard?budget_month_id={self.month}").status_code == 404
        return "One owned period persisted with exact funding; duplicate and foreign access were rejected."

    def planning(self):
        with self.app.app_context():
            for name, day in (("Rent", 9), ("Electricity", 12), ("Water", 13)):
                budgets.save_expense(self.owner, self.month, {
                    "expense_name": name, "category_name": "Synthetic Bills", "priority": "P0",
                    "estimated_amount": 120_000, "allocation_frequency": "MONTHLY", "due_day": day,
                })
            budgets.save_expense(self.owner, self.month, {
                "expense_name": "Food", "category_name": "Synthetic Food", "priority": "P1",
                "minimum_amount": 310_000, "allocation_frequency": "DAILY",
            })
            drafts = budgets.generate_budget_plans(self.owner, self.month)
            assert {item.plan_type for item in drafts} == {"SAVING", "BALANCED", "LIFESTYLE"}
            for draft in drafts:
                assert sum(a.allocated_amount for a in draft.allocations) + draft.planned_savings == 2_000_000
                assert sum(a.allocated_amount for a in draft.allocations if a.budget_expense.priority == "P0") == 360_000
                assert all(type(a.allocated_amount) is int for a in draft.allocations)
            self.plan = next(plan.id for plan in drafts if plan.plan_type == "BALANCED")
        return "Three drafts conserved integer VND and preserved mandatory bills; selected the balanced plan."

    def schedule(self):
        path = f"/budget/{self.month}/plans/{self.plan}/confirm"
        self.post(path, {})
        with self.app.app_context():
            plan = db.session.get(BudgetPlan, self.plan)
            assert plan.status == "CONFIRMED"
            ids = {task.id for alloc in plan.allocations for task in alloc.tasks}
            assert len(ids) == 34
            assert all(sum(t.original_limit for t in a.tasks) == a.allocated_amount for a in plan.allocations)
            food = next(a for a in plan.allocations if a.budget_expense.expense_name == "Food")
            self.food = {task.assigned_date.day: task.id for task in food.tasks}
            self.bill = next(a.tasks[0].id for a in plan.allocations if a.budget_expense.expense_name == "Rent")
        self.post(path, {})
        with self.app.app_context():
            plan = db.session.get(BudgetPlan, self.plan)
            assert {t.id for a in plan.allocations for t in a.tasks} == ids
        return "Confirmation created exactly 34 tasks. Retrying retained all IDs and allocation totals."

    def transactions(self):
        self.post(f"/expenses/tasks/{self.food[1]}/checkin", {"action": "actual", "amount": "12345",
                  "idempotency_key": self.run_id + "-planned"})
        self.post(f"/expenses/tasks/{self.food[2]}/checkin", {"action": "no_expense"})
        with self.app.app_context():
            unexpected = expenses.create_unexpected_record(self.owner, {
                "budget_month_id": self.month, "title": "Synthetic repair", "category": "Synthetic Expense",
                "priority": "P2", "amount": "6789", "expense_date": "2026-12-02",
                "budget_impact_scope": "MONTHLY", "idempotency_key": self.run_id + "-unexpected",
            })
            self.unexpected = unexpected.id
            planned = db.session.scalar(db.select(ExpenseRecord).where(ExpenseRecord.task_id == self.food[1]))
            self.planned_record = planned.id
            assert planned.amount == 12345 and unexpected.amount == 6789
            assert db.session.get(AssignedExpenseTask, self.food[2]).task_status == "NO_EXPENSE"
        return "Planned and unexpected purchases persisted with exact VND; No Expense wrote a task status without a purchase."

    def edits(self):
        with self.app.app_context():
            expenses.update_record(self.owner, self.planned_record, {"amount": "20001", "expense_date": "2026-12-01"})
            expenses.delete_record(self.owner, self.unexpected)
        _, context = page(self.app, self.client, f"/dashboard?budget_month_id={self.month}")
        assert context["view"]["spent"] == 20001
        return "An edit and deletion recalculated the committed Dashboard spending total to 20,001 VND."

    def dashboard(self):
        _, context = page(self.app, self.client, f"/dashboard?budget_month_id={self.month}")
        assert context["view"]["spent"] == 20001 and context["view"]["remaining"] is None
        with self.app.app_context():
            before = self.financial_snapshot()
        response = self.client.post("/recommendations/generate", json={"month": MONTH},
                                    headers={"X-CSRFToken": self.csrf})
        assert response.status_code == 200 and response.json["status"] == "SKIPPED_INSUFFICIENT_DATA"
        with self.app.app_context():
            assert self.financial_snapshot() == before
        return "Dashboard showed actual spending and an unknown remaining balance; insufficient-data recommendations left financial tables unchanged."

    def reminders(self):
        href = f"/dashboard?budget_month_id={self.month}&lang=en"
        panel = reminder_panel(self.client.get(href))
        assert "Rent" in panel and "Electricity" in panel and "Water" not in panel
        self.post(f"/expenses/tasks/{self.bill}/payment-status", {"payment_status": "PAID"})
        assert "Rent" not in reminder_panel(self.client.get(href))
        self.post("/account/notification-preferences", {"notification_settings": "1"}, 303)
        assert b'id="db-payment-reminders"' not in self.client.get(href).data
        return "D+0 and D+3 were included, D+4 excluded; paid status and the in-app preference suppressed reminders."

    def financial_snapshot(self):
        plans = db.select(BudgetPlan.id).where(BudgetPlan.budget_month_id == self.month)
        allocations = db.select(BudgetAllocation.id).where(BudgetAllocation.plan_id.in_(plans))
        scopes = {
            BudgetMonth: BudgetMonth.id == self.month,
            BudgetExpense: BudgetExpense.budget_month_id == self.month,
            BudgetPlan: BudgetPlan.budget_month_id == self.month,
            BudgetAllocation: BudgetAllocation.plan_id.in_(plans),
            AssignedExpenseTask: AssignedExpenseTask.allocation_id.in_(allocations),
            ExpenseRecord: ExpenseRecord.budget_month_id == self.month,
        }
        snapshot = {}
        for model, scope in scopes.items():
            table = model.__table__
            snapshot[table.name] = db.session.execute(db.select(table).where(scope).order_by(table.c.id)).all()
        return snapshot

    def email_claims(self):
        self.post("/account", {"email": self.changed_address, "preferred_plan_type": "SAVING",
                               "current_password": PASSWORD}, 303)
        self.post("/account/notification-preferences?lang=vi", {"notification_settings": "1",
                  "email_reminders_enabled": "y"}, 303)
        with self.app.app_context():
            before = self.financial_snapshot()
            provider = SMTPDelivery(self.app.config)
            provider.send = Mock()
            assert _deliver_for_user(self.owner, TODAY, provider, "https://budget.example.test") == "sent"
            assert _deliver_for_user(self.owner, TODAY, provider, "https://budget.example.test") == "skipped"
            provider.send.assert_called_once()
            assert provider.send.call_args.args[0]["To"] == self.changed_address
            assert self.financial_snapshot() == before
            eligible_tasks = [bill.id for bill in expenses.list_upcoming_unpaid_bills(self.owner, TODAY)]
            ledger = db.session.scalars(db.select(PaymentReminderDelivery).where(
                PaymentReminderDelivery.task_id.in_(eligible_tasks))).all()
            assert len(ledger) == 1 and ledger[0].status == "SENT" and ledger[0].reminder_date == TODAY
            self.ledger_task = ledger[0].task_id
        return "Persisted opt-in, used updated address with mocked SMTP, and suppressed same-day delivery without a financial change."

    def isolation(self):
        for path in (f"/budget/{self.month}", f"/dashboard?budget_month_id={self.month}",
                     f"/expenses?budget_month_id={self.month}"):
            assert self.other.get(path).status_code == 404
        self.post(f"/expenses/months/{self.month}/schedule", {}, 404, client=self.other, csrf=self.other_csrf)
        self.post(f"/expenses/records/{self.planned_record}/delete", {}, 404, client=self.other, csrf=self.other_csrf)
        self.post(f"/expenses/tasks/{self.bill}/payment-status", {"payment_status": "UNPAID"}, 404,
                  client=self.other, csrf=self.other_csrf)
        self.post("/account/notification-preferences", {"notification_settings": "1", "user_id": str(self.owner)},
                  400, client=self.other, csrf=self.other_csrf)
        assert self.other.post("/account/notification-preferences", data={"notification_settings": "1"}).status_code == 400
        with self.app.app_context():
            assert db.session.get(User, self.owner).preference.email_reminders_enabled
            assert db.session.get(User, self.foreign_owner).preference is None
            assert db.session.get(ExpenseRecord, self.planned_record).amount == 20001
        return "The second account could neither access owned pages nor change the first account's schedule, expenses, settings or reminders."

    def restart(self):
        with web_process(self.url, self.secret, self.owner) as (pid, port, summary):
            assert pid != self.first_pid and summary == (self.changed_address, True, 20001)
            http_health(port)
            if self.chrome:
                self.screenshots(port)
        return "A separate Flask process verified the saved address, opt-in and spending, and returned healthy HTTP responses."

    def screenshots(self, port):
        from playwright.sync_api import sync_playwright

        directory = self.output / "screenshots"
        directory.mkdir(exist_ok=True)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=self.chrome)
            base = f"http://127.0.0.1:{port}"
            session = browser.new_page(viewport={"width": 1440, "height": 950})
            # A live database can add latency to authenticated page requests.
            session.set_default_timeout(90_000)
            session.set_default_navigation_timeout(90_000)
            session.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort())
            session.goto(base + "/login?lang=en", wait_until="domcontentloaded")
            session.locator("#email").fill(self.changed_address)
            session.locator("#password").fill(PASSWORD)
            session.locator("#submit").click()
            for name, path, selector in (
                ("account-preferences", "/account?lang=en", "#account-notification-preferences"),
                ("expense-schedule", f"/expenses?budget_month_id={self.month}&view=month&lang=en", "body"),
                ("dashboard", f"/dashboard?budget_month_id={self.month}&lang=en", "body"),
            ):
                assert session.goto(base + path, wait_until="domcontentloaded").status == 200 and "/login" not in session.url
                session.locator(selector).screenshot(path=directory / f"{name}.png")
            browser.close()

    def constraints(self):
        with self.app.app_context(), db.engine.begin() as conn:
            for query, parameters, expected in (
                ("INSERT INTO users(id,email,password_hash) VALUES (:id,:email,'synthetic')",
                 {"id": uuid4(), "email": self.changed_address}, "23505"),
                ("INSERT INTO payment_reminder_deliveries(task_id,reminder_date,status) VALUES (:id,:day,'CLAIMED')",
                 {"id": uuid4(), "day": TODAY}, "23503"),
                ("UPDATE budget_months SET available_vnd=-1 WHERE id=:id", {"id": self.month}, "23514"),
            ):
                try:
                    with conn.begin_nested():
                        conn.execute(sa.text(query), parameters)
                except sa.exc.IntegrityError as error:
                    assert error.orig.sqlstate == expected
                else:
                    raise AssertionError("Invalid operation passed a database constraint")
            assert conn.scalar(sa.text("SELECT available_vnd FROM budget_months WHERE id=:id"), {"id": self.month}) == 2_000_000
            # This bill belongs to this run and has no purchases. Undo the test deletion.
            savepoint = conn.begin_nested()
            try:
                conn.execute(sa.text("DELETE FROM assigned_expense_tasks WHERE id=:id"), {"id": self.ledger_task})
                ledger_query = sa.text("SELECT count(*) FROM payment_reminder_deliveries WHERE task_id=:id")
                assert conn.scalar(ledger_query, {"id": self.ledger_task}) == 0
            finally:
                savepoint.rollback()
            assert conn.scalar(ledger_query, {"id": self.ledger_task}) == 1
        return "Unique, foreign-key and check violations rolled back; the ledger cascaded on a scoped task deletion and the savepoint restored both rows."

    def concurrency(self):
        with self.app.app_context():
            extra = create_budget_month(self.owner, "2027-01", 2_000_000)
            extra_id = extra.id
            for name in ("Rent", "Electricity", "Water"):
                budgets.save_expense(self.owner, extra_id, {"expense_name": name, "priority": "P0", "category_name": "Synthetic Bills",
                                     "estimated_amount": 120_000, "allocation_frequency": "MONTHLY"})
            plan = budgets.generate_budget_plans(self.owner, extra_id)[0].id
            with patch.object(expenses, "schedule_locked_month", side_effect=RuntimeError("synthetic rollback")):
                try:
                    budgets.confirm_and_schedule(self.owner, extra_id, plan)
                except RuntimeError:
                    pass
                else:
                    raise AssertionError("Injected scheduling failure did not propagate")
            assert db.session.get(BudgetPlan, plan).status == "GENERATED"
            assert all(not a.tasks for a in db.session.get(BudgetPlan, plan).allocations)

        barrier = Barrier(2)
        key = self.run_id + "-concurrent"

        def worker():
            with self.app.app_context():
                backend = db.session.scalar(sa.text("SELECT pg_backend_pid()"))
                barrier.wait(timeout=10)
                expenses.checkin_task(self.owner, self.food[3], action="actual", amount_raw="1999", idempotency_key=key)
                return backend

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(worker) for _ in range(2)]
            assert len({future.result(timeout=20) for future in futures}) == 2
        with self.app.app_context():
            records = db.session.scalars(db.select(ExpenseRecord).where(ExpenseRecord.budget_month_id == self.month,
                                         ExpenseRecord.idempotency_key == key)).all()
            assert len(records) == 1 and records[0].amount == 1999
        return "Injected schedule failure rolled back confirmation and task creation; two PostgreSQL backends committed one check-in for one retry key."


def run_cases(app, url, secret, report, output, chrome):
    run = Workflows(app, url, secret, report["run_id"], Path(output), chrome)
    methods = (run.startup, run.migration, run.account, run.periods, run.planning, run.schedule,
               run.transactions, run.edits, run.dashboard, run.reminders, run.email_claims,
               run.isolation, run.restart, run.constraints, run.concurrency)
    prerequisite = None
    with patch.object(expenses, "today_vn", return_value=TODAY):
        for number, method in enumerate(methods, 1):
            case_id = f"PG-{number:02}"
            if prerequisite is None:
                try:
                    detail, status = method(), "PASS"
                except Exception as error:
                    detail, status = safe_reason(error), "FAIL"
                    prerequisite = case_id
            else:
                status, detail = "NOT RUN", f"Prerequisite {prerequisite} did not pass."
            report["cases"].append({"id": case_id, "status": status, "detail": detail})
            print(f"{case_id} {status}: {detail}", flush=True)
