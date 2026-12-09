from datetime import date, datetime, timezone
import re
import smtplib
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import Mock

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app import create_app
from app.extensions import db
from app.mail import DeliveryRejected, DeliveryUncertain, SMTPDelivery
from app.models import AssignedExpenseTask, PaymentReminderDelivery, User, UserPreference
from app.modules import payment_reminders as reminders
from app.modules.accounts.services import register_user
from app.modules.expenses import presentation, services as expenses
from test_dashboard_payment_reminders import financial_snapshot, reminder_panel, seed_schedule


OWNER = "kan92-owner@example.com"
OTHER = "kan92-other@example.com"
PASSWORD = "synthetic-password"
SETTINGS = "/account/notification-preferences"
SMTP_CONFIG = dict(
    SMTP_HOST="127.0.0.1", SMTP_PORT=1025, SMTP_SECURITY="plain",
    SMTP_FROM="reminders@example.test", APP_URL="https://budget.example.test",
)


def save_preferences(client, *, email=False, in_app=True, lang="en"):
    data = {"notification_settings": "1", "budget_alerts_enabled": "y"}
    if email:
        data["email_reminders_enabled"] = "y"
    if in_app:
        data["payment_reminders_enabled"] = "y"
    response = client.post(f"{SETTINGS}?lang={lang}", data=data)
    assert response.status_code == 303


def run_reminders(app, *, exit_code=0):
    result = app.test_cli_runner().invoke(args=["send-payment-reminders"])
    assert result.exit_code == exit_code, (result.output, result.exception)
    assert OWNER not in result.output and OTHER not in result.output
    return result.output


def sign_in(client, email=OWNER):
    assert client.post("/login", data={"email": email, "password": PASSWORD}).status_code == 302


def set_clock(monkeypatch, value):
    monkeypatch.setattr(expenses, "today_vn", lambda: value)


@pytest.fixture
def mailbox(app, monkeypatch):
    app.config.update(SMTP_CONFIG)
    send = Mock()
    monkeypatch.setattr(SMTPDelivery, "send", send)
    return send


@pytest.fixture
def bill_schedule(app, client, monkeypatch, mailbox):
    set_clock(monkeypatch, date(2026, 12, 9))
    with app.app_context():
        owner = register_user(OWNER, PASSWORD)
        _, tasks = seed_schedule(owner.id, "2026-12", [
            ("Due today recurring", 9, True), ("Due on third day one-off", 12, False),
            ("Due on fourth day", 13, False), ("Overdue unpaid", 8, True),
            ("Already paid", 10, True), ("No due date", None, True), ("Legacy payment state", 11, False),
        ])
        expenses.set_payment_status(owner.id, tasks["Already paid"], "PAID")
        db.session.get(AssignedExpenseTask, tasks["Legacy payment state"]).payment_status = None
        db.session.commit()
        owner_id = owner.id
    sign_in(client)
    return owner_id, tasks


def test_ER_01_email_disabled_by_default(app, client, bill_schedule, mailbox):
    owner_id, _ = bill_schedule
    with app.app_context():
        assert db.session.get(User, owner_id).preference is None
        db.session.add(UserPreference(user_id=owner_id))
        db.session.commit()
        assert db.session.get(User, owner_id).preference.email_reminders_enabled is False
    assert "accepted: 0" in run_reminders(app)
    mailbox.assert_not_called()
    html = client.get("/account").get_data(as_text=True)
    checkbox = re.search(r'<input[^>]+name="email_reminders_enabled"[^>]*>', html).group()
    assert "checked" not in checkbox


def test_ER_02_opt_in_persists_on_reload_and_reauthentication(app, client, bill_schedule):
    save_preferences(client, email=True, lang="vi")
    assert client.post("/logout").status_code == 302
    sign_in(client)
    html = client.get("/account?lang=vi").get_data(as_text=True)
    assert re.search(r'<input[^>]+checked[^>]+name="email_reminders_enabled"', html)
    assert "Nhắc thanh toán qua email" in html
    with app.app_context():
        pref = db.session.get(User, bill_schedule[0]).preference
        assert pref.email_reminders_enabled and pref.email_reminder_locale == "vi"


def test_ER_03_opt_out_suppresses_subsequent_delivery(app, client, bill_schedule, mailbox, monkeypatch):
    save_preferences(client, email=True)
    run_reminders(app)
    save_preferences(client, email=False)
    set_clock(monkeypatch, date(2026, 12, 10))
    assert "accepted: 0" in run_reminders(app)
    mailbox.assert_called_once()


@pytest.mark.parametrize(("bill", "included"), [
    pytest.param("Due today recurring", True, id="ER-04"),
    pytest.param("Due on third day one-off", True, id="ER-05"),
    pytest.param("Due on fourth day", False, id="ER-06"),
    pytest.param("Overdue unpaid", False, id="ER-07"),
    pytest.param("Already paid", False, id="ER-08"),
    pytest.param("No due date", False, id="ER-09"),
    pytest.param("Legacy payment state", True, id="legacy-status"),
])
def test_email_eligibility(app, client, bill_schedule, mailbox, bill, included):
    save_preferences(client, email=True)
    assert "accepted: 1" in run_reminders(app)
    mailbox.assert_called_once()
    assert (bill in mailbox.call_args.args[0].get_content()) is included


def test_ER_10_repeated_runs_send_once_per_bill_per_local_day(app, client, bill_schedule, mailbox, monkeypatch):
    save_preferences(client, email=True)
    assert "accepted: 1" in run_reminders(app)
    assert "accepted: 0, skipped: 1" in run_reminders(app)
    mailbox.assert_called_once()
    set_clock(monkeypatch, date(2026, 12, 10))
    assert "accepted: 1" in run_reminders(app)
    assert mailbox.call_count == 2
    assert "Due today recurring" not in mailbox.call_args.args[0].get_content()


def test_ER_11_digests_and_preferences_are_owned(app, client, bill_schedule, mailbox):
    with app.app_context():
        other = register_user(OTHER, PASSWORD)
        other_id = other.id
        seed_schedule(other_id, "2026-12", [("Second account private bill", 9, True)])
        other.preference = UserPreference(email_reminders_enabled=True)
        db.session.commit()

    assert app.test_client().post(SETTINGS, data={"notification_settings": "1"}).status_code == 302
    forged = client.post(SETTINGS, data={"notification_settings": "1", "user_id": other_id})
    assert forged.status_code == 400
    save_preferences(client, email=True)
    assert "accepted: 2" in run_reminders(app)
    messages = {call.args[0]["To"]: call.args[0].get_content() for call in mailbox.call_args_list}
    assert set(messages) == {OWNER, OTHER}
    assert "Second account private bill" not in messages[OWNER]
    assert "Due today recurring" not in messages[OTHER]
    assert "Second account private bill" in messages[OTHER]


def test_ER_12_definite_provider_failure_can_retry(app, client, bill_schedule, mailbox):
    save_preferences(client, email=True)
    mailbox.side_effect = [DeliveryRejected("provider reply contains private content"), None]
    output = run_reminders(app, exit_code=1)
    assert "rejected: 1" in output and "private content" not in output
    with app.app_context():
        assert set(db.session.scalars(db.select(PaymentReminderDelivery.status))) == {"REJECTED"}
    assert "accepted: 1" in run_reminders(app)
    assert "accepted: 0" in run_reminders(app)
    assert mailbox.call_count == 2


def test_ER_13_dashboard_and_email_preferences_are_independent(app, client, bill_schedule, mailbox):
    save_preferences(client, email=False, in_app=True)
    assert "Due today recurring" in reminder_panel(client.get("/dashboard"))
    assert "accepted: 0" in run_reminders(app)
    save_preferences(client, email=True, in_app=False)
    assert b'id="db-payment-reminders"' not in client.get("/dashboard").data
    assert "accepted: 1" in run_reminders(app)
    mailbox.assert_called_once()


@pytest.mark.parametrize(("locale", "expected"), [
    ("en", ("Upcoming payment reminders", "2026-12-09", "120,000 VND", "Unpaid", "Account Settings")),
    ("vi", ("Nhắc thanh toán sắp đến hạn", "09/12/2026", "120.000 VND", "Chưa thanh toán", "Cài đặt tài khoản")),
])
def test_ER_14_localized_digest_content(app, client, bill_schedule, mailbox, locale, expected):
    save_preferences(client, email=True, lang=locale)
    run_reminders(app)
    message = mailbox.call_args.args[0]
    body = message.get_content()
    assert message["To"] == OWNER and message["From"] == SMTP_CONFIG["SMTP_FROM"]
    assert "Budget Companion" in message["Subject"] and expected[0] in message["Subject"]
    assert all(value in body for value in expected[1:])
    assert f"https://budget.example.test/account?lang={locale}#account-notification-preferences" in body
    assert all(str(task_id) not in body for task_id in bill_schedule[1].values())


def test_ER_15_email_crosses_month_boundary_dashboard_uses_selected_month(app, client, mailbox, monkeypatch):
    set_clock(monkeypatch, date(2026, 12, 30))
    with app.app_context():
        user = register_user(OWNER, PASSWORD)
        month, _ = seed_schedule(user.id, "2026-12", [("Current month bill", 31, True)])
        seed_schedule(user.id, "2027-01", [("Next month bill", 2, False), ("Next month too late", 3, True)])
    sign_in(client)
    save_preferences(client, email=True)
    assert "Next month bill" not in reminder_panel(client.get(f"/dashboard?budget_month_id={month}"))
    run_reminders(app)
    body = mailbox.call_args.args[0].get_content()
    assert "Current month bill" in body and "Next month bill" in body and "Next month too late" not in body


def test_ER_16_delivery_changes_only_the_delivery_ledger(app, client, bill_schedule):
    save_preferences(client, email=True)
    with app.app_context():
        before = financial_snapshot()
    run_reminders(app)
    with app.app_context():
        after = financial_snapshot()
        ledger = PaymentReminderDelivery.__tablename__
        assert len(after.pop(ledger)) == 3
        before.pop(ledger)
        assert after == before


def test_ER_17_uses_email_changed_in_account_settings(app, client, bill_schedule, mailbox):
    save_preferences(client, email=True)
    changed = "new-kan92@example.com"
    assert client.post("/account", data={
        "email": changed, "current_password": PASSWORD, "preferred_plan_type": "NONE",
    }).status_code == 303
    run_reminders(app)
    assert mailbox.call_args.args[0]["To"] == changed


def test_notification_csrf_is_enforced(app, client, bill_schedule):
    app.config["WTF_CSRF_ENABLED"] = True
    data = {"notification_settings": "1", "email_reminders_enabled": "y"}
    assert client.post(SETTINGS, data=data).status_code == 400
    html = client.get("/account").get_data(as_text=True)
    data["csrf_token"] = re.search(r'id="notifications-csrf-token"[^>]+value="([^"]+)"', html).group(1)
    assert client.post(SETTINGS, data=data).status_code == 303


@pytest.mark.parametrize("change", ["opt-out", "paid", "address", "midnight"])
def test_claim_is_revalidated_before_delivery(app, client, bill_schedule, mailbox, monkeypatch, change):
    save_preferences(client, email=True)
    owner_id, tasks = bill_schedule
    real_claim = reminders._claim_bills

    def claim_then_change(task_ids, reminder_date):
        claimed = real_claim(task_ids, reminder_date)
        if change == "opt-out":
            db.session.get(User, owner_id).preference.email_reminders_enabled = False
        elif change == "paid":
            expenses.set_payment_status(owner_id, tasks["Due today recurring"], "PAID")
        elif change == "address":
            db.session.get(User, owner_id).email = "current@example.test"
        else:
            set_clock(monkeypatch, date(2026, 12, 10))
        db.session.commit()
        return claimed

    monkeypatch.setattr(reminders, "_claim_bills", claim_then_change)
    run_reminders(app)
    if change in ("opt-out", "midnight"):
        mailbox.assert_not_called()
    elif change == "paid":
        assert "Due today recurring" not in mailbox.call_args.args[0].get_content()
    else:
        assert mailbox.call_args.args[0]["To"] == "current@example.test"
    with app.app_context():
        expected_claims = {"opt-out": 0, "midnight": 0, "paid": 2, "address": 3}[change]
        assert len(db.session.scalars(db.select(PaymentReminderDelivery)).all()) == expected_claims


def test_uses_vietnam_day_and_suppresses_empty_digests(app, client, bill_schedule, mailbox, monkeypatch):
    class FrozenClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 8, 17, tzinfo=timezone.utc).astimezone(tz)

    monkeypatch.setattr(presentation, "datetime", FrozenClock)
    monkeypatch.setattr(expenses, "today_vn", presentation.today_vn)
    save_preferences(client, email=True)
    assert "2026-12-09" in run_reminders(app)
    assert "Overdue unpaid" not in mailbox.call_args.args[0].get_content()
    set_clock(monkeypatch, date(2026, 12, 20))
    assert "accepted: 0, skipped: 1" in run_reminders(app)
    mailbox.assert_called_once()


def test_ambiguous_provider_outcome_retains_claims(app, client, bill_schedule, mailbox):
    save_preferences(client, email=True)
    mailbox.side_effect = DeliveryUncertain
    assert "uncertain: 1" in run_reminders(app, exit_code=1)
    with app.app_context():
        assert set(db.session.scalars(db.select(PaymentReminderDelivery.status))) == {"UNCERTAIN"}
    assert "accepted: 0" in run_reminders(app)
    mailbox.assert_called_once()


def test_acceptance_followed_by_database_failure_cannot_resend(app, client, bill_schedule, mailbox, monkeypatch):
    save_preferences(client, email=True)

    def fail(*args, **kwargs):
        raise SQLAlchemyError("synthetic database failure with private information")

    monkeypatch.setattr(reminders, "_resolve_claims", fail)
    assert "private information" not in run_reminders(app, exit_code=1)
    with app.app_context():
        assert set(db.session.scalars(db.select(PaymentReminderDelivery.status))) == {"CLAIMED"}
    assert "accepted: 0" in run_reminders(app)
    mailbox.assert_called_once()


def test_concurrent_runs_do_not_both_attempt_delivery(tmp_path, monkeypatch):
    app = create_app({
        "TESTING": True, "SECRET_KEY": "concurrency-test-only", **SMTP_CONFIG,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///" + (tmp_path / "concurrent.sqlite").as_posix(),
    })
    today = date(2026, 12, 9)
    set_clock(monkeypatch, today)
    with app.app_context():
        db.create_all()
        user = register_user(OWNER, PASSWORD)
        user_id = user.id
        seed_schedule(user_id, "2026-12", [("Concurrent one-off bill", 9, False)])
        user.preference = UserPreference(email_reminders_enabled=True)
        db.session.commit()

    started = Event()
    finish = Event()

    def send(_message):
        started.set()
        assert finish.wait(timeout=10)

    provider = Mock(side_effect=send)
    monkeypatch.setattr(SMTPDelivery, "send", provider)

    def deliver():
        with app.app_context():
            return reminders._deliver_for_user(user_id, today, SMTPDelivery(app.config), SMTP_CONFIG["APP_URL"])

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(deliver)
            try:
                assert started.wait(timeout=10), first.exception(timeout=1)
                assert pool.submit(deliver).result(timeout=10) == "skipped"
            finally:
                finish.set()
            assert first.result(timeout=10) == "sent"
        provider.assert_called_once()
    finally:
        with app.app_context():
            db.engine.dispose()


@pytest.mark.parametrize(("smtp_error", "expected"), [
    (smtplib.SMTPDataError(451, b"rejected"), DeliveryRejected),
    (smtplib.SMTPServerDisconnected(), DeliveryUncertain),
])
def test_smtp_distinguishes_rejection_from_lost_acknowledgment(monkeypatch, smtp_error, expected):
    smtp = Mock()
    smtp.send_message.side_effect = smtp_error
    monkeypatch.setattr(smtplib, "SMTP", Mock(return_value=smtp))
    with pytest.raises(expected):
        SMTPDelivery(SMTP_CONFIG).send(Mock())
    smtp.close.assert_called_once()
