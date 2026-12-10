"""KAN-97: PostgreSQL-specific transaction, concurrency, duplicate, and rollback tests.

Runs against the PostgreSQL database configured in TEST_DATABASE_URL (skipped when
TEST_DATABASE_URL is not a PostgreSQL URI so default SQLite CI remains unaffected).
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
import os
from threading import Barrier
import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app import create_app
from app.config import normalize_database_url
from app.extensions import db
from app.models import AssignedExpenseTask, ExpenseRecord, User
from app.modules.dashboard import services as dashboard_services
from app.modules.expenses import services
from tests.test_expenses import food_task, make_budget, schedule

PG_URI = normalize_database_url(os.getenv("TEST_DATABASE_URL", ""))
pytestmark = pytest.mark.skipif(
    not PG_URI.startswith("postgresql"),
    reason="Set TEST_DATABASE_URL to a PostgreSQL URI to run KAN-97 PostgreSQL concurrency tests.",
)


def _new_pg_app():
    application = create_app({
        "TESTING": True,
        "SECRET_KEY": "kan97-postgres-test-only",
        "WTF_CSRF_ENABLED": False,
        "SQLALCHEMY_DATABASE_URI": PG_URI,
    })
    with application.app_context():
        db.drop_all()
        db.create_all()
    return application


def _cleanup_pg_app(application):
    with application.app_context():
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


def _create_kan97_user_and_schedule(application, run_id: str):
    with application.app_context():
        user = User(email=f"kan97-{run_id}@example.com", password_hash="test-only")
        db.session.add(user)
        db.session.commit()
        data = make_budget(user.id, tracking=date(2026, 10, 15))
        task_id = food_task(schedule(data)).id
        return data, task_id


def test_kan97_postgres_concurrent_checkin_retries_share_one_record(monkeypatch):
    monkeypatch.setattr(services, "today_vn", lambda: date(2026, 10, 31))
    application = _new_pg_app()
    try:
        run_id = uuid.uuid4().hex[:8]
        data, task_id = _create_kan97_user_and_schedule(application, run_id)
        ready = Barrier(2, timeout=10)

        def worker():
            with application.app_context():
                ready.wait()
                services.checkin_task(
                    data["user"],
                    task_id,
                    action="actual",
                    amount_raw="26000",
                    idempotency_key=f"kan97-retry-{run_id}",
                )
                return services.get_submission(
                    data["user"], data["month"], f"kan97-retry-{run_id}"
                ).id

        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = list(pool.map(lambda _: worker(), range(2)))

        assert first == second
        with application.app_context():
            records = list(
                db.session.scalars(
                    db.select(ExpenseRecord).where(ExpenseRecord.task_id == task_id)
                )
            )
            assert len(records) == 1
            assert records[0].amount == 26000
            task = db.session.get(AssignedExpenseTask, task_id)
            assert task.task_status == "RECORDED"
    finally:
        _cleanup_pg_app(application)


def test_kan97_postgres_concurrent_actual_vs_no_expense_preserves_integrity(monkeypatch):
    monkeypatch.setattr(services, "today_vn", lambda: date(2026, 10, 31))
    application = _new_pg_app()
    try:
        run_id = uuid.uuid4().hex[:8]
        data, task_id = _create_kan97_user_and_schedule(application, run_id)
        ready = Barrier(2, timeout=10)

        def run_action(action: str):
            with application.app_context():
                ready.wait()
                try:
                    if action == "actual":
                        services.checkin_task(
                            data["user"],
                            task_id,
                            action="actual",
                            amount_raw="15000",
                            idempotency_key=f"kan97-race-{run_id}",
                        )
                    else:
                        services.checkin_task(data["user"], task_id, action="no_expense")
                    return "ok"
                except services.ExpenseConflict:
                    return "conflict"

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(run_action, ["actual", "no_expense"]))

        assert "ok" in outcomes
        with application.app_context():
            task = db.session.get(AssignedExpenseTask, task_id)
            records = list(
                db.session.scalars(
                    db.select(ExpenseRecord).where(ExpenseRecord.task_id == task_id)
                )
            )
            assert task.task_status == "RECORDED"
            assert len(records) == 1
            assert outcomes in (["ok", "conflict"], ["ok", "ok"])
    finally:
        _cleanup_pg_app(application)


def test_kan97_postgres_duplicate_rollback_and_dashboard_consistency(monkeypatch):
    monkeypatch.setattr(services, "today_vn", lambda: date(2026, 10, 31))
    application = _new_pg_app()
    try:
        run_id = uuid.uuid4().hex[:8]
        data, task_id = _create_kan97_user_and_schedule(application, run_id)

        # Session 1: Create unexpected expense with idempotency key
        with application.app_context():
            created = services.create_unexpected_record(
                data["user"],
                {
                    "budget_month_id": str(data["month"]),
                    "title": "Coffee",
                    "amount": "45000",
                    "expense_date": "2026-10-16",
                    "category": "Food",
                    "priority": "P1",
                    "idempotency_key": f"kan97-unexp-{run_id}",
                },
            )
            record_id = created.id

        # Session 2: Conflicting payload with same idempotency key must raise ExpenseConflict & rollback
        with application.app_context():
            with pytest.raises(services.ExpenseConflict):
                services.create_unexpected_record(
                    data["user"],
                    {
                        "budget_month_id": str(data["month"]),
                        "title": "Different Item",
                        "amount": "99000",
                        "expense_date": "2026-10-16",
                        "category": "Food",
                        "priority": "P1",
                        "idempotency_key": f"kan97-unexp-{run_id}",
                    },
                )
            assert db.session.scalar(db.select(db.func.count(ExpenseRecord.id))) == 1

        # Session 3: Planned check-in, verify Dashboard reflects spending, then delete & verify rollback to UNRECORDED
        with application.app_context():
            services.checkin_task(
                data["user"],
                task_id,
                action="actual",
                amount_raw="30000",
                idempotency_key=f"kan97-plan-{run_id}",
            )
            dash = dashboard_services.build_dashboard(data["user"], data["month"])
            assert dash["spent"] == 75000

        with application.app_context():
            planned_rec = services.get_submission(
                data["user"], data["month"], f"kan97-plan-{run_id}"
            )
            services.delete_record(data["user"], planned_rec.id)
            services.delete_record(data["user"], record_id)

        with application.app_context():
            task = services.get_task(data["user"], task_id)
            assert task.task_status == "PENDING"
            assert task.display_status == "UNRECORDED"
            dash_after = dashboard_services.build_dashboard(data["user"], data["month"])
            assert dash_after["spent"] == 0
    finally:
        _cleanup_pg_app(application)


def test_kan97_postgres_check_constraints_enforced(monkeypatch):
    monkeypatch.setattr(services, "today_vn", lambda: date(2026, 10, 31))
    application = _new_pg_app()
    try:
        run_id = uuid.uuid4().hex[:8]
        data, task_id = _create_kan97_user_and_schedule(application, run_id)

        with application.app_context():
            bad_record = ExpenseRecord(
                budget_month_id=data["month"],
                task_id=task_id,
                category_id=None,
                amount=-100,
                expense_date=date(2026, 10, 15),
                record_type="PLANNED",
            )
            db.session.add(bad_record)
            with pytest.raises(IntegrityError):
                db.session.commit()
            db.session.rollback()
            assert db.session.scalar(db.select(db.func.count(ExpenseRecord.id))) == 0
    finally:
        _cleanup_pg_app(application)
