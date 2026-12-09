"""Deliver opted-in digests from the canonical expense schedule."""

from collections import Counter
from email.message import EmailMessage
from email.utils import formatdate
from uuid import uuid4

import click
from flask import current_app
from flask.cli import with_appcontext
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.i18n import DEFAULT_LANGUAGE, SUPPORTED_LANGUAGES, format_money
from app.mail import DeliveryRejected, DeliveryUncertain, MailConfigurationError, SMTPDelivery, public_application_url
from app.models import PaymentReminderDelivery, User, UserPreference
from app.modules.expenses import services as expenses


def build_reminder_message(sender, recipient, locale, application_url, bills):
    language = locale if locale in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE
    subject = {
        "en": "Budget Companion | Upcoming payment reminders",
        "vi": "Budget Companion | Nhắc thanh toán sắp đến hạn",
    }[language]
    body = current_app.jinja_env.get_template(f"emails/payment_reminder.{language}.txt").render(
        bills=bills, application_url=application_url, money=lambda amount: format_money(amount, language),
    )
    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = subject
    message["Date"] = formatdate()
    message["Message-ID"] = f"<{uuid4().hex}@{sender.rsplit('@', 1)[1]}>"
    message.set_content(body, charset="utf-8", cte="quoted-printable")
    return message


def _claim_bills(task_ids, reminder_date):
    if not task_ids:
        return []
    table = PaymentReminderDelivery.__table__
    insert = {"sqlite": sqlite_insert, "postgresql": postgres_insert}[db.session.get_bind().dialect.name]
    statement = insert(table).on_conflict_do_update(
        index_elements=list(table.primary_key.columns),
        set_={"status": "CLAIMED", "claimed_at": db.func.now()},
        where=table.c.status == "REJECTED",
    )
    statement = statement.returning(table.c.task_id)
    # Use the same insertion order in competing workers, even if dates were edited.
    rows = [dict(task_id=task_id, reminder_date=reminder_date, status="CLAIMED") for task_id in sorted(task_ids)]
    claimed = db.session.scalars(statement, rows).all()
    db.session.commit()
    return claimed


def _resolve_claims(task_ids, reminder_date, status=None):
    if not task_ids:
        return
    table = PaymentReminderDelivery.__table__
    where = (table.c.task_id.in_(task_ids), table.c.reminder_date == reminder_date, table.c.status == "CLAIMED")
    statement = table.delete() if status is None else table.update().values(status=status)
    db.session.execute(statement.where(*where))


def _deliver_for_user(user_id, reminder_date, delivery, application_url):
    candidates = expenses.list_upcoming_unpaid_bills(user_id, reminder_date)
    claimed = set(_claim_bills([bill.id for bill in candidates], reminder_date))
    if not claimed:
        return "skipped"

    # The claim commit ends the initial read. Reload tasks, opt-in and address before SMTP.
    bills = [bill for bill in expenses.list_upcoming_unpaid_bills(user_id, reminder_date) if bill.id in claimed]
    account = db.session.execute(
        db.select(User.email, UserPreference.email_reminder_locale)
        .join(UserPreference, UserPreference.user_id == User.id)
        .where(User.id == user_id, User.is_active.is_(True), UserPreference.email_reminders_enabled.is_(True))
    ).one_or_none()
    if account is None or not bills or expenses.today_vn() != reminder_date:
        _resolve_claims(claimed, reminder_date)
        db.session.commit()
        return "skipped"

    message = build_reminder_message(delivery.sender, account.email, account.email_reminder_locale, application_url, bills)
    active = {bill.id for bill in bills}
    try:
        delivery.send(message)
    except DeliveryRejected:
        status, outcome = "REJECTED", "rejected"
    except DeliveryUncertain:
        status, outcome = "UNCERTAIN", "uncertain"
    else:
        status, outcome = "SENT", "sent"
    _resolve_claims(active, reminder_date, status)
    _resolve_claims(claimed - active, reminder_date)
    db.session.commit()
    return outcome


@click.command("send-payment-reminders")
@with_appcontext
def send_payment_reminders():
    """Send upcoming payment reminders to opted-in accounts."""
    try:
        delivery = SMTPDelivery(current_app.config)
        application_url = public_application_url(current_app.config)
    except MailConfigurationError as error:
        raise click.ClickException(str(error)) from None

    results = Counter()
    reminder_date = expenses.today_vn()
    try:
        user_ids = db.session.scalars(
            db.select(User.id).join(UserPreference, UserPreference.user_id == User.id)
            .where(User.is_active.is_(True), UserPreference.email_reminders_enabled.is_(True))
            .order_by(User.id)
        ).all()
        for user_id in user_ids:
            results[_deliver_for_user(user_id, reminder_date, delivery, application_url)] += 1
    except SQLAlchemyError:
        db.session.rollback()
        raise click.ClickException("Database operation failed. Existing claims are retained for delivery reconciliation.") from None

    click.echo(
        f"Payment reminder digests for {reminder_date} (Vietnam) — "
        f"accepted: {results['sent']}, skipped: {results['skipped']}, "
        f"rejected: {results['rejected']}, uncertain: {results['uncertain']}."
    )
    if results["rejected"] or results["uncertain"]:
        raise click.ClickException("Some reminders were not confirmed by the provider. See the delivery runbook.")
