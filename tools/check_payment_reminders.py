"""Run the UC31 browser checks locally against a newly migrated synthetic database."""

import argparse
from datetime import date
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch
from urllib.parse import urlsplit

from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from flask_migrate import upgrade
from playwright.sync_api import expect, sync_playwright
from sqlalchemy.pool import NullPool
from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from app import create_app
from app.extensions import db
from app.modules.accounts.services import register_user
from app.modules.expenses import services as expenses
from test_dashboard_payment_reminders import seed_schedule

OWNER = "reminders-browser@example.com"
OTHER = "other-reminders-browser@example.com"
PASSWORD = "uc31-synthetic-password"
PANEL = "#db-payment-reminders"
TODAY = "Synthetic due today"
UPCOMING = "Synthetic upcoming bill"
PRIVATE = "Synthetic private bill"


def sign_in(page, base, email):
    page.goto(f"{base}/login?lang=en")
    page.locator("#email").fill(email)
    page.locator("#password").fill(PASSWORD)
    page.locator('form [type="submit"]').click()
    page.wait_for_url("**/account")


def check_owner(page, base, month, task_id, evidence):
    sign_in(page, base, OWNER)
    overview = f"{base}/dashboard?budget_month_id={month}"
    page.goto(overview + "&lang=en")
    reminders = page.locator(PANEL)
    expect(reminders.get_by_role("heading", name="Payment reminders")).to_be_visible()
    expect(reminders.locator("li")).to_have_count(2)
    expect(reminders.locator("li").first).to_contain_text("Due today 2026-12-05")
    expect(reminders.locator("li").first).to_contain_text("Unpaid")
    expect(reminders.locator("li").first).to_contain_text("Planned amount 120,000 ₫")
    expect(reminders.locator("li").last).to_contain_text("Due 2026-12-08")
    expect(reminders.locator("li").last).to_contain_text(UPCOMING)
    expect(page.get_by_text(PRIVATE, exact=True)).to_have_count(0)
    reminders.screenshot(path=evidence / "reminders-en-desktop.png")
    print("PASS: default enabled, due today, upcoming, planned VND, and owner isolation")

    for width in (320, 390):
        page.set_viewport_size({"width": width, "height": 844})
        page.goto(overview + "&lang=vi")
        expect(page.locator("html")).to_have_attribute("lang", "vi")
        expect(reminders.get_by_role("heading", name="Nhắc thanh toán")).to_be_visible()
        expect(reminders.locator("li").first).to_contain_text("Đến hạn hôm nay 05/12/2026")
        expect(reminders.locator("li").first).to_contain_text("Chưa thanh toán")
        expect(reminders.locator("li").first).to_contain_text("Số tiền dự kiến 120.000 ₫")
        assert reminders.evaluate("(panel) => panel.scrollWidth <= panel.clientWidth")
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    reminders.screenshot(path=evidence / "reminders-vi-mobile.png")
    print("PASS: EN and VI localization and no horizontal overflow at 320 and 390 px")

    page.goto(f"{base}/account?lang=vi")
    setting = page.get_by_role("checkbox", name="Nhắc thanh toán trên Tổng quan", exact=True)
    expect(setting).to_be_checked()
    setting.uncheck()
    page.get_by_role("button", name="Lưu tùy chọn").click()
    expect(page.get_by_role("status")).to_contain_text("Đã lưu tùy chọn thông báo")
    expect(setting).not_to_be_checked()
    page.goto(overview + "&lang=vi")
    expect(reminders).to_have_count(0)
    expect(page.locator('[data-db-value="spent"]')).to_be_visible()

    page.goto(f"{base}/account?lang=en")
    page.get_by_role("checkbox", name="Budget alerts").uncheck()
    page.get_by_role("checkbox", name="Payment reminders on the Dashboard", exact=True).check()
    page.get_by_role("button", name="Save preferences").click()
    expect(page.get_by_role("status")).to_contain_text("Your notification preferences were saved.")
    page.goto(overview + "&lang=en")
    expect(reminders.locator("li")).to_have_count(2)
    print("PASS: Account disables and re-enables reminders independently of budget alerts and spending")

    reminders.get_by_role("link", name=TODAY).click()
    page.wait_for_url(f"**/expenses?**#payment-{task_id}")
    payment_form = page.locator(f"#payment-{task_id}")
    payment_form.get_by_role("button", name="Mark paid").click()
    expect(payment_form.get_by_role("button", name="Mark unpaid")).to_be_visible()
    expect(page.get_by_text("Payment status updated.", exact=True)).to_be_visible()
    page.goto(overview + "&lang=en")
    expect(reminders.get_by_text(TODAY, exact=True)).to_have_count(0)
    expect(reminders.get_by_role("link", name=UPCOMING)).to_be_visible()
    reminders.screenshot(path=evidence / "reminders-after-payment.png")
    print("PASS: reminder links to Expense Planning and disappears after Mark paid")


def browser_context(browser, base):
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    context.set_default_timeout(10_000)
    local_address = urlsplit(base).netloc
    context.route("**/*", lambda route: route.continue_()
                  if urlsplit(route.request.url).netloc == local_address else route.abort())
    return context


def run_browser(app, evidence):
    with app.app_context():
        upgrade(directory=str(ROOT / "migrations"))
        with db.engine.connect() as connection:
            revision = MigrationContext.configure(connection).get_current_revision()
        assert [revision] == ScriptDirectory(str(ROOT / "migrations")).get_heads()
        print(f"Fresh SQLite migrated to {revision}")
        owner = register_user(OWNER, PASSWORD)
        other = register_user(OTHER, PASSWORD)
        own_month, tasks = seed_schedule(owner.id, "2026-12", [(TODAY, 5, True), (UPCOMING, 8, False)])
        other_month, _ = seed_schedule(other.id, "2026-12", [(PRIVATE, 5, True)])

    server = make_server("127.0.0.1", 0, app, threaded=True)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="chrome", args=["--disable-background-networking"])
            print(f"Chrome {browser.version}, loopback requests only")
            with browser_context(browser, base) as owner_context:
                check_owner(owner_context.new_page(), base, own_month, tasks[TODAY], evidence)
            with browser_context(browser, base) as other_context:
                page = other_context.new_page()
                sign_in(page, base, OTHER)
                page.goto(f"{base}/dashboard?budget_month_id={other_month}&lang=en")
                expect(page.locator(PANEL).get_by_role("link", name=PRIVATE)).to_be_visible()
                expect(page.get_by_text(UPCOMING, exact=True)).to_have_count(0)
                response = page.goto(f"{base}/dashboard?budget_month_id={own_month}")
                assert response.status == 404
                expect(page.get_by_text(UPCOMING, exact=True)).to_have_count(0)
                print("PASS: second account sees its own reminders and gets 404 for the owner's month")
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
        with app.app_context():
            db.engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path, help="Directory for synthetic screenshots")
    evidence = parser.parse_args().evidence.resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="budget-uc31-browser-") as directory:
        uri = "sqlite:///" + (Path(directory) / "reminders.sqlite").as_posix()
        app = create_app({
            "TESTING": True, "SECRET_KEY": "uc31-local-browser-only", "SQLALCHEMY_DATABASE_URI": uri,
            "SESSION_COOKIE_SECURE": False, "SQLALCHEMY_ENGINE_OPTIONS": {"poolclass": NullPool},
        })
        with patch.object(expenses, "today_vn", return_value=date(2026, 12, 5)):
            run_browser(app, evidence)


if __name__ == "__main__":
    main()
