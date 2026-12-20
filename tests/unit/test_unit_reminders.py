import smtplib
from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app import mail
from app.modules import payment_reminders as reminders


@pytest.mark.parametrize("url", ["ftp://example.org", "https://user@example.org", "", "https://x/?key=1"])
def test_invalid_base_url(url):
    with pytest.raises(mail.MailConfigurationError):
        mail.public_application_url({"APP_URL": url})


@pytest.mark.parametrize("setting", [dict(SMTP_PORT=0), dict(SMTP_PORT=65536), dict(SMTP_SECURITY="bad"),
                                     dict(SMTP_TIMEOUT=0), dict(SMTP_USERNAME="only"), dict(SMTP_HOST="")])
def test_configuration_rejected(setting):
    with pytest.raises(mail.MailConfigurationError):
        mail.SMTPDelivery(dict(SMTP_HOST="example.org", SMTP_FROM="mail@example.org") | setting)


@pytest.mark.parametrize("mode", ["starttls", "ssl", "refused", "timeout", "offline"])
def test_transport_outcomes(mode, stub):
    smtp = Mock()
    connect = stub(smtplib, "SMTP", smtp)
    stub(smtplib, "SMTP_SSL", smtp)
    stub(mail.ssl, "create_default_context", object())
    delivery = mail.SMTPDelivery(dict(SMTP_HOST="example.org", SMTP_FROM="mail@example.org",
                                      SMTP_USERNAME="test", SMTP_PASSWORD="example",
                                      SMTP_SECURITY="ssl" if mode == "ssl" else "starttls"))
    if mode == "offline":
        connect.side_effect = OSError()
    if mode == "refused":
        smtp.send_message.side_effect = smtplib.SMTPRecipientsRefused({})
    if mode == "timeout":
        smtp.send_message.side_effect = TimeoutError()
    if mode in ("ssl", "starttls"):
        delivery.send("message")
        assert smtp.starttls.called == (mode == "starttls")
        smtp.login.assert_called_once()
        smtp.send_message.assert_called_once_with("message")
    else:
        with pytest.raises(mail.DeliveryUncertain if mode == "timeout" else mail.DeliveryRejected):
            delivery.send("message")
    assert smtp.close.called == (mode != "offline")


@pytest.mark.parametrize("dialect", ["sqlite", "postgresql"])
def test_claim_is_committed_before_delivery(store, dialect):
    store.get_bind.return_value.dialect.name = dialect
    task_id = uuid4()
    store.scalars.return_value.all.return_value = [task_id]
    today = date(2026, 4, 1)
    assert reminders._claim_bills([task_id], today) == [task_id]
    assert store.scalars.call_args.args[1] == [dict(task_id=task_id, reminder_date=today, status="CLAIMED")]
    store.commit.assert_called_once()
    reminders._resolve_claims([task_id], today, "SENT")
    assert store.execute.call_args.args[0].is_update
    reminders._resolve_claims([task_id], today)
    assert store.execute.call_args.args[0].is_delete


@pytest.mark.parametrize("outcome", ["sent", "rejected", "uncertain", "skipped"])
def test_delivery_rechecks_opt_in(web, store, stub, owner, outcome):
    today = date(2026, 4, 1)
    task = SimpleNamespace(id=uuid4(), title="Rent", payment_due_date=today, current_limit=100000)
    delivery = Mock(sender="mail@example.org")
    delivery.send.side_effect = {"rejected": mail.DeliveryRejected, "uncertain": mail.DeliveryUncertain}.get(outcome)
    stub(reminders.expenses, "today_vn", today)
    stub(reminders.expenses, "list_upcoming_unpaid_bills", [task])
    stub(reminders, "_claim_bills", [task.id])
    resolve = stub(reminders, "_resolve_claims", None)
    account = SimpleNamespace(email=owner.email, email_reminder_locale="en")
    store.execute.return_value.one_or_none.return_value = None if outcome == "skipped" else account
    url = mail.public_application_url({"APP_URL": "https://example.org/"})
    assert url == "https://example.org"
    with web.app_context():
        assert reminders._deliver_for_user(owner.id, today, delivery, url) == outcome
    if outcome == "skipped":
        delivery.send.assert_not_called()
        resolve.assert_called_once_with({task.id}, today)
    else:
        resolve.assert_any_call({task.id}, today, outcome.upper())
        message = delivery.send.call_args.args[0]
        assert message["To"] == owner.email and "100,000 VND" in message.get_content()
