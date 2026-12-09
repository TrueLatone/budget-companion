"""Capture Account Settings and real loopback SMTP digests with synthetic data."""

import argparse
from datetime import date
from email import policy
from email.parser import BytesParser
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from aiosmtpd.controller import Controller
from flask_migrate import upgrade
from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from app import create_app
from app.extensions import db
from app.modules.accounts.services import register_user
from app.modules.expenses import services as expenses
from test_dashboard_payment_reminders import seed_schedule


RECIPIENT = "kan92-capture@example.com"
PASSWORD = "synthetic-browser-password"
PANEL = "#account-notification-preferences"
EMAIL = "#email_reminders_enabled"
IN_APP = "#payment_reminders_enabled"


class Capture:
    def __init__(self):
        self.messages = []

    async def handle_DATA(self, _server, _session, envelope):
        if envelope.rcpt_tos != [RECIPIENT]:
            return "550 Synthetic evidence recipient required"
        self.messages.append(envelope.original_content)
        return "250 Evidence captured locally"


def open_account(page, base, language):
    page.goto(f"{base}/login?lang={language}")
    page.locator("#email").fill(RECIPIENT)
    page.locator("#password").fill(PASSWORD)
    page.locator("#submit").click()
    page.goto(f"{base}/account?lang={language}")
    expect(page.locator(PANEL)).to_be_visible()


def run_delivery(app, accepted):
    result = app.test_cli_runner().invoke(args=["send-payment-reminders"])
    assert result.exit_code == 0, (result.output, result.exception)
    assert f"accepted: {accepted}" in result.output, result.output
    print(result.output.strip(), flush=True)


def verify_browser_and_mail(app, base, capture, args, next_day):
    assets = {
        "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css": args.bootstrap / "css/bootstrap.min.css",
        "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js": args.bootstrap / "js/bootstrap.bundle.min.js",
    }

    def route_local_assets(route):
        url = route.request.url
        if url in assets:
            route.fulfill(path=assets[url])
        elif url.startswith(base + "/"):
            route.continue_()
        else:
            route.abort()

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chrome)
        print(f"Chromium {browser.version}", flush=True)
        desktop = browser.new_context(viewport={"width": 1440, "height": 950})
        desktop.route("**/*", route_local_assets)
        page = desktop.new_page()
        open_account(page, base, "en")
        expect(page.locator(EMAIL)).not_to_be_checked()
        expect(page.locator(IN_APP)).to_be_checked()
        page.locator(PANEL).screenshot(path=args.output / "account-en-default.png")

        page.locator(IN_APP).uncheck()
        page.locator(EMAIL).check()
        page.locator("#save_preferences").click()
        expect(page.locator(PANEL).get_by_role("status")).to_be_visible()
        expect(page.locator(EMAIL)).to_be_checked()
        expect(page.locator(IN_APP)).not_to_be_checked()
        page.goto(f"{base}/dashboard?lang=en")
        expect(page.locator("#db-payment-reminders")).to_have_count(0)
        desktop.close()

        run_delivery(app, 1)
        run_delivery(app, 0)
        assert len(capture.messages) == 1

        mobile = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        mobile.route("**/*", route_local_assets)
        page = mobile.new_page()
        open_account(page, base, "vi")
        expect(page.locator(EMAIL)).to_be_checked()
        expect(page.locator(IN_APP)).not_to_be_checked()
        page.locator("#save_preferences").click()
        expect(page.locator(PANEL).get_by_role("status")).to_be_visible()
        expect(page.get_by_text("Nhắc thanh toán qua email", exact=True)).to_be_visible()
        assert page.locator(PANEL).bounding_box()["width"] <= 390
        page.locator(PANEL).screenshot(path=args.output / "account-vi-mobile-opted-in.png")
        next_day()
        run_delivery(app, 1)

        page.locator(EMAIL).uncheck()
        page.locator(IN_APP).check()
        page.locator("#save_preferences").click()
        expect(page.locator(PANEL).get_by_role("status")).to_be_visible()
        expect(page.locator(EMAIL)).not_to_be_checked()
        expect(page.locator(IN_APP)).to_be_checked()
        run_delivery(app, 0)
        browser.close()

    assert len(capture.messages) == 2
    for language, raw in zip(("en", "vi"), capture.messages):
        message = BytesParser(policy=policy.default).parsebytes(raw)
        body = message.get_content()
        assert message["To"] == RECIPIENT and "Budget Companion" in message["Subject"]
        assert "Synthetic water bill" in body and "Synthetic January internet" in body
        assert "Synthetic outside window" not in body and "Synthetic paid bill" not in body
        assert ("Unpaid" if language == "en" else "Chưa thanh toán") in body
        (args.output / f"loopback-reminder-{language}.eml").write_bytes(raw)
    print("PASS Account Settings, reauthentication, responsive EN/VI controls and two loopback SMTP captures.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chrome", required=True, type=Path)
    parser.add_argument("--bootstrap", required=True, type=Path, help="Bootstrap 5.3.3 dist directory")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    capture = Capture()
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    smtp = Controller(capture, hostname="127.0.0.1", port=port)
    day = date(2026, 12, 30)

    def next_day():
        nonlocal day
        day = date(2026, 12, 31)

    with TemporaryDirectory(prefix="kan92-capture-") as directory, patch.object(expenses, "today_vn", lambda: day):
        app = create_app({
            "TESTING": True, "SECRET_KEY": "local-capture-only", "WTF_CSRF_ENABLED": True,
            "SESSION_COOKIE_SECURE": False, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{Path(directory).as_posix()}/capture.sqlite",
            "SMTP_HOST": "127.0.0.1", "SMTP_PORT": port, "SMTP_SECURITY": "plain",
            "SMTP_FROM": "reminders@example.test", "SMTP_USERNAME": None, "SMTP_PASSWORD": None,
            "APP_URL": "https://budget.example.test",
        })
        with app.app_context():
            upgrade(directory=str(ROOT / "migrations"))
            owner = register_user(RECIPIENT, PASSWORD)
            _, tasks = seed_schedule(owner.id, "2026-12", [
                ("Synthetic water bill", 31, True), ("Synthetic paid bill", 31, False),
            ])
            expenses.set_payment_status(owner.id, tasks["Synthetic paid bill"], "PAID")
            seed_schedule(owner.id, "2027-01", [
                ("Synthetic January internet", 2, False), ("Synthetic outside window", 4, True),
            ])

        server = make_server("127.0.0.1", 0, app, threaded=True)
        worker = Thread(target=server.serve_forever, daemon=True)
        smtp.start()
        worker.start()
        try:
            verify_browser_and_mail(app, f"http://127.0.0.1:{server.server_port}", capture, args, next_day)
        finally:
            server.shutdown()
            worker.join()
            server.server_close()
            smtp.stop()
            with app.app_context():
                db.engine.dispose()


if __name__ == "__main__":
    main()
