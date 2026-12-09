"""Verify KAN-92 in two empty databases in a disposable loopback PostgreSQL cluster."""

import argparse
from datetime import date
from pathlib import Path
import sys
from unittest.mock import patch
from uuid import uuid4

from flask_migrate import upgrade
from sqlalchemy import MetaData, inspect, text

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from app import create_app
from app.extensions import db
from app.mail import SMTPDelivery
from app.models import PaymentReminderDelivery, User, UserPreference
from app.modules.accounts.services import register_user
from app.modules.expenses import services as expenses
from test_dashboard_payment_reminders import seed_schedule


def migrate_and_check(port, database, previous):
    app = create_app({
        "TESTING": True, "SECRET_KEY": "local-postgres-test-only",
        "SQLALCHEMY_DATABASE_URI": f"postgresql+psycopg://kan92@127.0.0.1:{port}/{database}",
        "SMTP_HOST": "127.0.0.1", "SMTP_PORT": 1025, "SMTP_SECURITY": "plain",
        "SMTP_FROM": "reminders@example.test", "SMTP_USERNAME": None, "SMTP_PASSWORD": None,
        "APP_URL": "https://budget.example.test",
    })
    migrations = str(ROOT / "migrations")
    with app.app_context(), patch.object(expenses, "today_vn", lambda: date(2026, 12, 9)):
        try:
            assert inspect(db.engine).get_table_names() == [], "Use an empty test database."
            upgrade(directory=migrations, revision="19a01e000004" if previous else "head")
            user = register_user("kan92-postgres@example.test", "synthetic-password")
            user_id = user.id
            seed_schedule(user_id, "2026-12", [("Synthetic PostgreSQL bill", 9, False)])

            if previous:
                old = MetaData()
                old.reflect(bind=db.engine)
                prefs = old.tables["user_preferences"]
                with db.engine.begin() as connection:
                    connection.execute(prefs.insert().values(
                        id=uuid4(), user_id=user_id, preferred_plan_type="SAVING",
                        budget_alerts_enabled=False, payment_reminders_enabled=False,
                    ))
                    existing = {
                        table.name: connection.execute(db.select(table).order_by(*table.primary_key.columns)).all()
                        for table in old.sorted_tables if table.name not in {"alembic_version", "user_preferences"}
                    }
                db.session.remove()
                upgrade(directory=migrations)
                with db.engine.connect() as connection:
                    for name, rows in existing.items():
                        table = old.tables[name]
                        assert connection.execute(db.select(table).order_by(*table.primary_key.columns)).all() == rows
                pref = db.session.scalar(db.select(UserPreference).where(UserPreference.user_id == user_id))
                assert pref.preferred_plan_type == "SAVING"
                assert not pref.budget_alerts_enabled and not pref.payment_reminders_enabled
                assert not pref.email_reminders_enabled and pref.email_reminder_locale is None
            else:
                pref = UserPreference(user_id=user_id)
                db.session.add(pref)
                db.session.commit()
                assert not pref.email_reminders_enabled

            assert db.session.scalar(text("SELECT version_num FROM alembic_version")) == "19a01e000005"
            assert set(inspect(db.engine).get_table_names()) == set(db.metadata.tables) | {"alembic_version"}
            pref.email_reminders_enabled = True
            db.session.commit()
            with patch.object(SMTPDelivery, "send") as provider:
                runner = app.test_cli_runner()
                for expected in (1, 0):
                    result = runner.invoke(args=["send-payment-reminders"])
                    assert result.exit_code == 0 and f"accepted: {expected}" in result.output, result.output
                provider.assert_called_once()
            assert db.session.scalars(db.select(PaymentReminderDelivery.status)).all() == ["SENT"]
            assert db.session.get(User, user_id).email == "kan92-postgres@example.test"
            label = "previous Build 4 upgrade and row preservation" if previous else "fresh migration"
            print(f"PASS PostgreSQL {label}, opt-in defaults, mocked CLI and repeated-run deduplication.", flush=True)
        finally:
            db.session.remove()
            db.engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    options = parser.parse_args()
    migrate_and_check(options.port, "kan92_fresh", previous=False)
    migrate_and_check(options.port, "kan92_build4", previous=True)
