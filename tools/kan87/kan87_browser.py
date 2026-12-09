"""KAN-87 case execution in Chrome against an isolated Build 4 worktree."""

import argparse
from contextlib import contextmanager
from datetime import date, datetime, time
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from flask_migrate import upgrade
from playwright.sync_api import expect, sync_playwright
from sqlalchemy.pool import NullPool
from werkzeug.security import check_password_hash
from werkzeug.serving import make_server

ROOT = Path.cwd()
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tools")]

from app import create_app
from app.extensions import db
from app.models import AssignedExpenseTask, BudgetMonth, User, UserPreference
from app.modules.accounts.services import register_user
from app.modules.budget_periods.services import create_budget_month
from app.modules.expenses import presentation, services as expenses
from check_payment_reminders import browser_context
from test_dashboard_payment_reminders import financial_snapshot, seed_schedule

OWNER = "kan87-owner@example.com"
OTHER = "kan87-private@example.com"
INACTIVE = "kan87-inactive@example.com"
FRESH = "kan87-new@example.com"
UPDATED = "kan87-updated@example.com"
BILLS = "kan87-bills@example.com"
PASSWORD = "kan87-demo-password"
REMINDERS = "#db-payment-reminders"


class BrowserDependencyUnavailable(RuntimeError):
    pass


class Run:
    def __init__(self, app, base, browser, target, clock):
        self.app = app
        self.base = base
        self.browser = browser
        self.target = target
        self.clock = clock
        self.results = []

    @contextmanager
    def page(self):
        with browser_context(self.browser, self.base) as context:
            yield context.new_page()

    @contextmanager
    def case(self, identifier, page, actual, screenshot=False, method="Chrome and SQLite inspection"):
        result = {"id": identifier, "method": method, "actual": actual, "status": "PASS"}
        target = page.locator(screenshot) if isinstance(screenshot, str) else page
        try:
            yield
            if screenshot:
                target.screenshot(path=self.target / f"{identifier}.png")
                result["screenshot"] = f"{identifier}.png"
        except Exception as error:
            result["status"] = "BLOCKED" if isinstance(error, BrowserDependencyUnavailable) else "FAIL"
            result["actual"] = str(error) or "A case assertion failed."
            result["step"] = urlsplit(page.url).path
            if screenshot:
                try:
                    target.screenshot(path=self.target / f"{identifier}-fail.png", timeout=3000)
                    result["screenshot"] = f"{identifier}-fail.png"
                except Exception:
                    pass
        self.results.append(result)
        (self.target / "browser-results.json").write_text(
            json.dumps(self.results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"{result['status']} {identifier} {result['actual']}", flush=True)

    def open(self, page, path):
        return page.goto(self.base + path)

    def login(self, page, email=OWNER, password=PASSWORD, remember=False, success=True):
        self.open(page, "/login?lang=en")
        page.locator("#email").fill(email)
        page.locator("#password").fill(password)
        if remember:
            page.locator("#remember").check()
        page.locator("#submit").click()
        if success:
            expect(page.locator("#email")).to_have_value(email)
            assert urlsplit(page.url).path == "/account", page.url
        else:
            expect(page.get_by_role("alert").first).to_be_visible()

    def register(self, page, email, password=PASSWORD, confirmation=None):
        self.open(page, "/register?lang=en")
        page.locator("#email").fill(email)
        page.locator("#password").fill(password)
        page.locator("#confirm_password").fill(password if confirmation is None else confirmation)
        page.locator("#submit").click()

    def private(self, page, path):
        response = page.request.get(self.base + path, max_redirects=0)
        assert response.status == 302 and urlsplit(response.headers["location"]).path == "/login"

    def snapshot(self):
        with self.app.app_context():
            return financial_snapshot()

    def user_rows(self, email=None):
        with self.app.app_context():
            statement = db.select(User.email, User.password_hash)
            if email is not None:
                statement = statement.where(User.email == email)
            return db.session.execute(statement).all()


def registration(run):
    with run.page() as page:
        with run.case("TC-UC01-01", page, "Registration redirected to Login and stored one normalized address and a verified password hash."):
            run.register(page, "  KAN87-NEW@EXAMPLE.COM  ")
            expect(page.locator("#login-title")).to_be_visible()
            saved, = run.user_rows(FRESH)
            assert saved.password_hash != PASSWORD and check_password_hash(saved.password_hash, PASSWORD)
            run.private(page, "/account")
        with run.case("TC-UC01-02", page, "Blank and malformed email each produced validation feedback and no account."):
            before = run.user_rows()
            for address in ("", "kan87-bad-address"):
                run.register(page, address)
                expect(page.locator("#email + [role=alert]")).to_be_visible()
            assert run.user_rows() == before
        with run.case("TC-UC01-03", page, "Lengths 8 and 128 registered. Lengths 7 and 129 returned validation and stored no users."):
            for length in (7, 8, 128, 129):
                address = f"kan87-length-{length}@example.com"
                run.register(page, address, "x" * length)
                if length in (8, 128):
                    expect(page.locator("#login-title")).to_be_visible()
                    assert len(run.user_rows(address)) == 1
                else:
                    expect(page.get_by_role("alert").first).to_be_visible()
                    assert run.user_rows(address) == []
        with run.case("TC-UC01-04", page, "Mismatched confirmation was rejected. Correcting the field created one account and opened Login."):
            address = "kan87-confirm@example.com"
            run.register(page, address, confirmation="other-synthetic-password")
            expect(page.get_by_role("alert").first).to_be_visible()
            assert not run.user_rows(address)
            page.locator("#password").fill(PASSWORD)
            page.locator("#confirm_password").fill(PASSWORD)
            page.locator("#submit").click()
            expect(page.locator("#login-title")).to_be_visible()
            assert len(run.user_rows(address)) == 1
        with run.case("TC-UC01-05", page, "A case and whitespace variant was rejected. The original account and hash were preserved."):
            before = run.user_rows()
            run.register(page, "  KAN87-NEW@EXAMPLE.COM  ")
            expect(page.get_by_role("alert").first).to_contain_text("already")
            assert run.user_rows() == before


def login_logout(run, october):
    with run.page() as page:
        with run.case("TC-UC02-02", page, "Wrong password, blank email and blank password all produced feedback and protected Account redirects."):
            for address, password in ((OWNER, "wrong-password"), ("", PASSWORD), (OWNER, "")):
                run.login(page, address, password, success=False)
                run.private(page, "/account")
        with run.case("TC-UC02-03", page, "The inactive account with valid credentials received login feedback and no Account access."):
            run.login(page, INACTIVE, success=False)
            run.private(page, "/account")
        with run.case("TC-UC02-04", page, "Checked Remember created a persistent session cookie. Unchecked created a session cookie. Both opened Account and logged out."):
            for remember in (True, False):
                run.login(page, remember=remember)
                cookie, = [cookie for cookie in page.context.cookies() if cookie["name"] == "session"]
                assert (cookie["expires"] > 0) == remember
                page.locator("#account-sign-out").click()
                expect(page.locator("#login-title")).to_be_visible()
                run.private(page, "/account")
        with run.case("TC-UC02-01", page, "Valid credentials opened the owner's Account and the owned Budget Period Management list."):
            run.login(page)
            page.get_by_role("link", name="Manage budget months").last.click()
            assert urlsplit(page.url).path == "/budget-periods"
            expect(page.get_by_text("10/2026", exact=True).first).to_be_visible()
        with run.case("TC-UC02-05", page, "Visiting Login with an active session redirected to the same authenticated Account."):
            run.open(page, "/login")
            expect(page.locator("#email")).to_have_value(OWNER)
            assert urlsplit(page.url).path == "/account"
        with run.case("TC-UC03-01", page, "Account sign-out opened Login. The former private session was invalid and database rows were unchanged."):
            before = run.snapshot()
            run.open(page, "/account")
            page.locator("#account-sign-out").click()
            expect(page.locator("#login-title")).to_be_visible()
            run.private(page, "/account")
            assert run.snapshot() == before
        with run.case("TC-UC03-02", page, "After logout, revisiting the saved Account URL required Login and did not display the owner."):
            run.login(page)
            saved = page.url
            page.locator("#account-sign-out").click()
            page.goto(saved)
            expect(page.locator("#login-title")).to_be_visible()
            expect(page.locator("#email")).not_to_have_value(OWNER)
        with run.case("TC-UC03-03", page, "The owned Dashboard worked before logout and required Login after logout and reload."):
            run.login(page)
            route = f"/dashboard?budget_month_id={october}"
            assert run.open(page, route).status == 200
            run.open(page, "/account")
            page.locator("#account-sign-out").click()
            run.open(page, route)
            expect(page.locator("#login-title")).to_be_visible()
            page.reload()
            expect(page.locator("#login-title")).to_be_visible()
        with run.case("TC-UC03-04", page, "Submitting an existing logout form after deleting its session cookie opened Login. Account and Dashboard stayed protected.", True):
            run.login(page)
            page.context.clear_cookies(name="session")
            page.locator("#account-sign-out").click()
            expect(page.locator("#login-title")).to_be_visible()
            run.private(page, "/account")
            run.private(page, "/dashboard")
        with run.case("TC-UC03-05", page, "Account required sign-in after logout and accepted a fresh valid authentication."):
            run.login(page)
            page.locator("#account-sign-out").click()
            run.private(page, "/account")
            run.login(page)


def profile_preferences(run):
    with run.page() as page:
        run.login(page)
        with run.case("TC-UC04-02", page, "BALANCED persisted after reload. All monthly funds and the other user's settings were unchanged."):
            before = run.snapshot()
            expect(page.locator(".bc-account-funds")).to_contain_text("4,000,000")
            page.locator("#preferred_plan_type").select_option("BALANCED")
            page.locator("form.bc-form #submit").click()
            expect(page.get_by_text("Your profile settings were saved.")).to_be_visible()
            page.reload()
            expect(page.locator("#preferred_plan_type")).to_have_value("BALANCED")
            after = run.snapshot()
            assert after["budget_months"] == before["budget_months"]
            assert [r for r in before["user_preferences"] if r.user_id != run.owner_id] == [
                r for r in after["user_preferences"] if r.user_id != run.owner_id
            ]
        with run.case("TC-UC04-03", page, "Submitting an invalid plan selection displayed field validation and preserved BALANCED without a write."):
            before = run.snapshot()
            page.locator("#preferred_plan_type").evaluate(
                "(select) => { select.add(new Option('Invalid', 'INVALID')); select.value = 'INVALID'; }"
            )
            page.locator("form.bc-form #submit").click()
            expect(page.locator("#preferred_plan_type-errors")).to_be_visible()
            run.open(page, "/account?lang=en")
            expect(page.locator("#preferred_plan_type")).to_have_value("BALANCED")
            assert run.snapshot() == before
        with run.case("TC-UC04-04", page, "Cancelling edited values reopened the saved email and plan choice without a write."):
            before = run.snapshot()
            page.locator("#email").fill("kan87-unsaved@example.com")
            page.locator("#preferred_plan_type").select_option("MANUAL")
            page.get_by_role("link", name="Cancel", exact=True).click()
            expect(page.locator("#email")).to_have_value(OWNER)
            expect(page.locator("#preferred_plan_type")).to_have_value("BALANCED")
            assert run.snapshot() == before

        def save():
            page.get_by_role("button", name="Save preferences").click()
            expect(page.get_by_text("Your notification preferences were saved.")).to_be_visible()
            page.reload()

        alerts = page.locator("#budget_alerts_enabled")
        reminders = page.locator("#payment_reminders_enabled")
        alerts.uncheck()
        save()
        with run.case("TC-UC07-01", page, "Previously disabled budget alerts saved as enabled and reloaded. The reminder choice and the other account stayed unchanged."):
            before = run.snapshot()
            expect(alerts).not_to_be_checked()
            alerts.check()
            save()
            expect(alerts).to_be_checked()
            expect(reminders).to_be_checked()
            after = run.snapshot()
            assert after["budget_months"] == before["budget_months"]
            assert [r for r in before["user_preferences"] if r.user_id != run.owner_id] == [
                r for r in after["user_preferences"] if r.user_id != run.owner_id
            ]
        with run.case("TC-UC07-02", page, "The originally checked reminder category saved as off and remained off after fresh authentication."):
            expect(reminders).to_be_checked()
            reminders.uncheck()
            save()
            expect(reminders).not_to_be_checked()
            page.locator("#account-sign-out").click()
            run.login(page)
            expect(reminders).not_to_be_checked()
            expect(alerts).to_be_checked()
        with run.case("TC-UC07-03", page, "Both settings changed in one submit and persisted independently. Financial data matched the pre-submit snapshot."):
            before = run.snapshot()
            alerts.uncheck()
            reminders.check()
            save()
            expect(alerts).not_to_be_checked()
            expect(reminders).to_be_checked()
            after = run.snapshot()
            assert {k: v for k, v in after.items() if k != "user_preferences"} == {
                k: v for k, v in before.items() if k != "user_preferences"
            }
            assert [r for r in before["user_preferences"] if r.user_id != run.owner_id] == [
                r for r in after["user_preferences"] if r.user_id != run.owner_id
            ]
        with run.case("TC-UC07-04", page, "Leaving without saving preserved the saved toggle values and all database rows."):
            before = run.snapshot()
            run.open(page, "/dashboard")
            run.open(page, "/account")
            expect(alerts).not_to_be_checked()
            expect(reminders).to_be_checked()
            assert run.snapshot() == before
        with run.case("TC-UC04-01", page, "Changing the normalized email with the current password persisted the update, preserved the other account and allowed login only with the new email.", True):
            other = run.user_rows(OTHER)
            page.locator("#email").fill("  KAN87-UPDATED@EXAMPLE.COM  ")
            page.locator("#current_password").fill(PASSWORD)
            page.locator("form.bc-form #submit").click()
            expect(page.get_by_text("Your profile settings were saved.")).to_be_visible()
            page.reload()
            expect(page.locator("#email")).to_have_value(UPDATED)
            assert run.user_rows(OTHER) == other
            page.locator("#account-sign-out").click()
            run.login(page, OWNER, success=False)
            run.login(page, UPDATED)


def period_navigation(run, october, november, december, january):
    with run.page() as page:
        run.login(page)
        start = f"/dashboard?budget_month_id={october}&lang=en"
        with run.case("TC-UC06-01", page, "Only owned months were in the selector. Opening November selected it and displayed the seeded 100,000 VND."):
            run.open(page, start)
            selector = page.locator("#workspace-month")
            assert set(selector.locator("option").evaluate_all("(options) => options.map(o => o.value)")) == {
                str(month) for month in (october, november, december, january)
            }
            selector.select_option(str(november))
            page.locator(".ws-month-switcher button").click()
            expect(selector).to_have_value(str(november))
            expect(page.locator('[data-db-value="spent"]')).to_have_text("100,000 ₫")
        with run.case("TC-UC06-02", page, "My Budget, Expenses, Spending Tips and Overview all kept the October ID and loaded successfully."):
            run.open(page, start)
            for area in ("budgets", "expenses", "recommendations", "dashboard"):
                page.locator(f'[data-workspace-page="{area}"]').click()
                assert parse_qs(urlsplit(page.url).query)["budget_month_id"] == [str(october)]
                expect(page.locator(f'[data-workspace-page="{area}"]')).to_have_attribute("aria-current", "page")
        with run.case("TC-UC06-04", page, "August was absent from the owner's period list. The Create budget month form opened."):
            run.open(page, start)
            page.locator(".ws-month-switcher a").click()
            expect(page.get_by_text("08/2026", exact=True)).to_have_count(0)
            page.locator('a[href$="/budget-periods/new"]').first.click()
            expect(page.locator("#budget-form-title")).to_be_visible()
        with run.case("BP-04", page, "Selecting December and January showed the corresponding 4,700,000 and 4,000,000 VND funds and preserved financial rows."):
            before = run.snapshot()
            run.open(page, "/budget-periods")
            for month, amount in ((december, "4,700,000"), (january, "4,000,000")):
                form = page.locator(f'form[action="/budget-periods/{month}/select"]')
                expect(form.locator("xpath=ancestor::tr")).to_contain_text(amount)
                form.locator("button").click()
                run.open(page, "/dashboard")
                expect(page.locator("#workspace-month")).to_have_value(str(month))
                run.open(page, "/budget-periods")
            assert run.snapshot() == before
        with run.case("TC-UC06-06", page, "At 360 × 780 the sidebar opened, closed with Escape, and kept October on navigation. Dashboard had no horizontal overflow.", True):
            page.set_viewport_size({"width": 360, "height": 780})
            run.open(page, start)
            toggle = page.locator("[data-sidebar-toggle]")
            toggle.click()
            expect(toggle).to_have_attribute("aria-expanded", "true")
            page.keyboard.press("Escape")
            expect(toggle).to_have_attribute("aria-expanded", "false")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            toggle.click()
            page.locator('[data-workspace-page="budgets"]').click()
            assert parse_qs(urlsplit(page.url).query)["budget_month_id"] == [str(october)]
        with run.case("TC-UC06-07", page, "EN persisted into Expense Planning. October and the English previous/next-month labels were present.", True):
            page.set_viewport_size({"width": 1440, "height": 900})
            run.open(page, start.replace("lang=en", "lang=vi"))
            page.locator('.ws-language-option[hreflang="en"]').click()
            page.locator('[data-workspace-page="expenses"]').click()
            expect(page.locator("html")).to_have_attribute("lang", "en")
            expect(page.locator("#workspace-month")).to_have_value(str(october))
            expect(page.get_by_role("link", name="Previous month", exact=True)).to_be_visible()
            expect(page.get_by_role("link", name="Next month", exact=True)).to_be_visible()
    with run.page() as page:
        run.login(page, FRESH)
        with run.case("TC-UC06-03", page, "A newly registered account saw a Create action and an empty Dashboard without financial metrics."):
            run.open(page, "/dashboard")
            expect(page.locator('a[href$="/budget-periods/new"]').last).to_be_visible()
            expect(page.locator("[data-db-value]")).to_have_count(0)
        with run.case("KAN87-X01", page, "An account registered through Chrome signed in, created its December period with 7,000,000 VND and reached My Budget with zero plans.", True):
            run.open(page, "/budget-periods")
            page.locator('a[href$="/budget-periods/new"]').first.click()
            page.locator("#month").fill("12/2026")
            page.locator("#tracking_start_day").fill("5")
            page.locator("#available_vnd").fill("7000000")
            page.locator("#submit").click()
            expect(page.get_by_text("12/2026", exact=True).first).to_be_visible()
            page.get_by_role("link", name="View budget", exact=True).click()
            assert urlsplit(page.url).path.startswith("/budget/")
            with run.app.app_context():
                user = db.session.scalar(db.select(User).where(User.email == FRESH))
                month, = db.session.scalars(db.select(BudgetMonth).where(BudgetMonth.user_id == user.id))
                assert month.available_vnd == 7_000_000 and month.tracking_start_date == date(2026, 12, 5)
                assert not month.plans


def payment_reminders(run, month, next_month, foreign, tasks):
    with run.page() as page:
        run.login(page, BILLS)
        url = f"/dashboard?budget_month_id={month}&lang=en"
        panel = page.locator(REMINDERS)
        run.open(page, url)
        with run.case("TC-UC31-01", page, "Due today and the upcoming one-off showed name, ISO date, Unpaid, and labeled planned VND. The read preserved every database row.", REMINDERS):
            before = run.snapshot()
            page.reload()
            expect(panel.locator("li")).to_have_count(2)
            expect(panel.locator("li").first).to_contain_text("Due today 2026-12-05")
            expect(panel.locator("li").first).to_contain_text("Unpaid")
            expect(panel.locator("li").first).to_contain_text("Planned amount 120,000 ₫")
            expect(panel.get_by_role("link", name="Upcoming one-off")).to_be_visible()
            assert run.snapshot() == before
        with run.case("TC-UC31-03", page, "The undated bill was absent. The eligible comparison bill remained visible and all rows matched the pre-read snapshot."):
            before = run.snapshot()
            page.reload()
            expect(panel.get_by_text("Undated bill", exact=True)).to_have_count(0)
            expect(panel.get_by_role("link", name="Due today bill")).to_be_visible()
            assert run.snapshot() == before
        with run.case("TC-UC31-04", page, "The paid bill was absent. Marking today's remaining bill Paid in Expense Planning removed its reminder, with no expense record or task-status change."):
            before = run.snapshot()
            expect(panel.get_by_text("Already paid bill", exact=True)).to_have_count(0)
            panel.get_by_role("link", name="Due today bill").click()
            page.locator(f"#payment-{tasks['Due today bill']}").get_by_role("button", name="Mark paid", exact=True).click()
            expect(page.get_by_text("Payment status updated.", exact=True)).to_be_visible()
            after = run.snapshot()
            table = AssignedExpenseTask.__tablename__
            assert {k: v for k, v in before.items() if k != table} == {k: v for k, v in after.items() if k != table}
            task_id = tasks["Due today bill"]
            expected = [
                dict(row._mapping, payment_status="PAID") if row.id == task_id else dict(row._mapping)
                for row in before[table]
            ]
            assert [dict(row._mapping) for row in after[table]] == expected
            run.open(page, url)
            expect(panel.get_by_text("Due today bill", exact=True)).to_have_count(0)
            expect(panel.get_by_text("Upcoming one-off", exact=True)).to_be_visible()
        with run.case("TC-UC31-05", page, "An authenticated foreign month request returned 404 and North utility remained private. No rows changed."):
            before = run.snapshot()
            expect(panel.get_by_text("North utility", exact=True)).to_have_count(0)
            response = run.open(page, f"/dashboard?budget_month_id={foreign}")
            assert response.status == 404
            expect(page.get_by_text("North utility", exact=True)).to_have_count(0)
            assert run.snapshot() == before
        with run.case("TC-UC31-02", page, "The empty reminder message appeared when no unpaid bills met the active window. No rows changed.", REMINDERS):
            run.clock.today = date(2026, 12, 10)
            before = run.snapshot()
            run.open(page, url)
            expect(panel).to_contain_text("No unpaid payments are due today or in the next three days")
            expect(panel.locator("li")).to_have_count(0)
            assert run.snapshot() == before
        with run.case("KAN87-X06", page, "December 30 showed the December 31 bill. Selecting January showed January 2 at +3 and excluded January 3 at +4. Each month displayed its own bills."):
            run.clock.today = date(2026, 12, 30)
            run.open(page, url)
            expect(panel.get_by_role("link", name="Year-end bill")).to_be_visible()
            expect(panel.get_by_text("New-year bill", exact=True)).to_have_count(0)
            run.open(page, f"/dashboard?budget_month_id={next_month}&lang=en")
            expect(panel.get_by_role("link", name="New-year bill")).to_be_visible()
            expect(panel.get_by_text("Outside next window", exact=True)).to_have_count(0)
            expect(panel.get_by_text("Year-end bill", exact=True)).to_have_count(0)
        with run.case("KAN87-X07", page, "In VI, reminders showed due date and VND at 320 and 390 px without page overflow. Saving off hid the panel while recorded spending remained visible. Re-enabling restored it.", REMINDERS):
            run.clock.today = date(2026, 12, 5)
            for width in (320, 390):
                page.set_viewport_size({"width": width, "height": 844})
                run.open(page, url.replace("lang=en", "lang=vi"))
                expect(panel.get_by_role("heading", name="Nhắc thanh toán")).to_be_visible()
                expect(panel).to_contain_text("08/12/2026")
                expect(panel).to_contain_text("120.000 ₫")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            run.open(page, "/account?lang=vi")
            page.locator("#payment_reminders_enabled").uncheck()
            page.get_by_role("button", name="Lưu tùy chọn").click()
            expect(page.get_by_text("Đã lưu tùy chọn thông báo của bạn.")).to_be_visible()
            run.open(page, url)
            expect(panel).to_have_count(0)
            expect(page.locator('[data-db-value="spent"]')).to_be_visible()
            run.open(page, "/account?lang=vi")
            page.locator("#payment_reminders_enabled").check()
            page.get_by_role("button", name="Lưu tùy chọn").click()
            run.open(page, url.replace("lang=en", "lang=vi"))
            expect(panel.get_by_role("link", name="Upcoming one-off")).to_be_visible()
        run.clock.today = date(2026, 12, 5)


def period_creation(run):
    run.clock.today = date(2026, 11, 1)
    with run.page() as page:
        run.register(page, FRESH)
        run.login(page, FRESH)

        def submit(month):
            run.open(page, "/budget-periods/new?lang=en")
            page.locator("#month").fill(month)
            page.locator("#available_vnd").fill("7000000")
            page.locator("#submit").click()

        with run.case("BP-03", page, "Both invalid month combinations displayed validation. The new account still had no owned periods."):
            before = run.snapshot()
            for value in ("2026-13", "2026"):
                submit(value)
                expect(page.locator("#month").locator("xpath=ancestor::div[contains(@class, 'bc-form-group')]").get_by_role("alert").first).to_be_visible()
            assert run.snapshot() == before
        with run.case("BP-01", page, "The form created one selected November 2026 period with 7,000,000 VND. Reload kept the selected period. Plan and task counts stayed at zero for the period."):
            submit("11/2026")
            expect(page.get_by_text("11/2026", exact=True)).to_be_visible()
            expect(page.get_by_text("Selected", exact=True)).to_be_visible()
            page.reload()
            expect(page.get_by_text("7,000,000 VND", exact=True)).to_be_visible()
            with run.app.app_context():
                user = db.session.scalar(db.select(User).where(User.email == FRESH))
                month, = db.session.scalars(db.select(BudgetMonth).where(BudgetMonth.user_id == user.id))
                assert month.month_start == date(2026, 11, 1) and not month.plans
        with run.case("BP-02", page, "Repeating the same November submission showed the duplicate message and an Open month link. All saved rows remained unchanged."):
            before = run.snapshot()
            submit("11/2026")
            expect(page.get_by_role("alert").first).to_contain_text("already have a budget period")
            expect(page.get_by_role("link", name="Open month", exact=True)).to_be_visible()
            assert run.snapshot() == before


def seed(app):
    with app.app_context():
        upgrade(directory=str(ROOT / "migrations"))
        with db.engine.connect() as connection:
            revision = MigrationContext.configure(connection).get_current_revision()
        assert [revision] == ScriptDirectory(str(ROOT / "migrations")).get_heads()
        print(f"Disposable SQLite migrated to {revision}")
        owner = register_user(OWNER, PASSWORD)
        other = register_user(OTHER, PASSWORD)
        inactive = register_user(INACTIVE, PASSWORD)
        inactive.is_active = False
        other.preference = UserPreference(budget_alerts_enabled=True, payment_reminders_enabled=False)
        db.session.commit()
        bill_user = register_user(BILLS, PASSWORD)
        october = create_budget_month(owner.id, "2026-10", 6_000_000).id
        november = create_budget_month(owner.id, "2026-11", 4_000_000).id
        december = create_budget_month(owner.id, "2026-12", 4_700_000).id
        january = create_budget_month(owner.id, "2027-01", 4_000_000).id
        expenses.create_unexpected_record(owner.id, {
            "budget_month_id": november, "title": "Synthetic November purchase", "category": "Groceries",
            "priority": "P2", "amount": "100000", "budget_impact_scope": "MONTHLY",
            "expense_date": "2026-11-09", "idempotency_key": "kan87-fixture-november",
        })
        foreign, _ = seed_schedule(other.id, "2026-12", [("North utility", 5, True)])
        create_budget_month(other.id, "2026-10", 3_000_000)
        current, tasks = seed_schedule(bill_user.id, "2026-12", [
            ("Due today bill", 5, True), ("Already paid bill", 6, True), ("Upcoming one-off", 8, False),
            ("Overdue bill", 4, True), ("Undated bill", None, True), ("Year-end bill", 31, True),
        ])
        expenses.set_payment_status(bill_user.id, tasks["Already paid bill"], "PAID")
        next_month, _ = seed_schedule(bill_user.id, "2027-01", [
            ("New-year bill", 2, True), ("Outside next window", 3, False),
        ])
        return owner.id, (october, november, december, january), (current, next_month, foreign, tasks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--suite", choices=("account", "profile", "periods", "reminders", "cross", "modal"), default="account")
    args = parser.parse_args()
    target = args.evidence.resolve()
    target.mkdir(parents=True, exist_ok=True)
    clock = SimpleNamespace(today=date(2026, 12, 5))
    with TemporaryDirectory(prefix="kan87-sqlite-") as temporary:
        uri = "sqlite:///" + (Path(temporary) / "kan87.sqlite").as_posix()
        app = create_app({
            "TESTING": True, "SECRET_KEY": "kan87-disposable-only", "SQLALCHEMY_DATABASE_URI": uri,
            "SESSION_COOKIE_SECURE": False, "SQLALCHEMY_ENGINE_OPTIONS": {"poolclass": NullPool},
        })
        overlay = lambda: datetime.combine(clock.today, time(12), tzinfo=presentation.VN_TZ)
        with patch.object(presentation, "vn_now", side_effect=overlay), patch.object(expenses, "today_vn", side_effect=lambda: clock.today):
            owner, periods, bills = seed(app)
            server = make_server("127.0.0.1", 0, app, threaded=True)
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(channel="chrome", args=["--disable-background-networking"])
                    print(f"Chrome {browser.version}. Loopback browser requests only.")
                    run = Run(app, f"http://127.0.0.1:{server.server_port}", browser, target, clock)
                    run.owner_id = owner
                    if args.suite == "cross":
                        from kan87_integration import run_cross_module
                        run_cross_module(run)
                    elif args.suite == "modal":
                        from kan87_integration import check_modal_activation
                        check_modal_activation(run, periods[1])
                    elif args.suite == "reminders":
                        payment_reminders(run, *bills)
                    elif args.suite == "periods":
                        period_creation(run)
                        from kan87_integration import verify_original_schedule
                        verify_original_schedule(run)
                    else:
                        if args.suite == "account":
                            registration(run)
                            login_logout(run, periods[0])
                            period_navigation(run, *periods)
                            payment_reminders(run, *bills)
                        profile_preferences(run)
                    browser.close()
                    return int(any(result["status"] != "PASS" for result in run.results))
            finally:
                server.shutdown()
                server.server_close()
                thread.join()
                with app.app_context():
                    db.engine.dispose()


if __name__ == "__main__":
    sys.modules["kan87_browser"] = sys.modules[__name__]
    raise SystemExit(main())
