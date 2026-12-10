"""KAN-97: PostgreSQL-specific transaction, concurrency, duplicate, and rollback tests.

Runs against the PostgreSQL database configured in TEST_DATABASE_URL (skipped when
TEST_DATABASE_URL is not a PostgreSQL URI so default SQLite CI remains unaffected).

Set TEST_SCHEMA_MODE=migrated to exercise the Alembic-managed schema instead of
letting db.create_all() rebuild it; the schema is truncated before every test.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
import os
from threading import Barrier
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app import create_app
from app.config import normalize_database_url
from app.extensions import db
from app.models import AssignedExpenseTask, ExpenseRecord, User
from app.modules.dashboard import services as dashboard_services
from app.modules.expenses import services
from tests.test_expenses import food_task, make_budget, schedule

PG_URI = normalize_database_url(os.getenv("TEST_DATABASE_URL", ""))
MIGRATED_SCHEMA = (
    PG_URI.startswith("postgresql")
    and os.getenv("TEST_SCHEMA_MODE", "create").strip().lower() == "migrated"
)
pytestmark = pytest.mark.skipif(
    not PG_URI.startswith("postgresql"),
    reason="Set TEST_DATABASE_URL to a PostgreSQL URI to run KAN-97 PostgreSQL concurrency tests.",
)


def _truncate_application_tables():
    tables = ", ".join(f'"{table.name}"' for table in db.metadata.sorted_tables)
    if tables:
        db.session.execute(text(f"TRUNCATE TABLE {tables} RESTART IDENTITY CASCADE"))
        db.session.commit()


def _reset_pg_schema(application):
    with application.app_context():
        if MIGRATED_SCHEMA:
            from flask_migrate import upgrade

            upgrade()  # no-op once the database already sits at head
            _truncate_application_tables()
        else:
            db.drop_all()
            db.create_all()


def _new_pg_app():
    application = create_app({
        "TESTING": True,
        "SECRET_KEY": "kan97-postgres-test-only",
        "WTF_CSRF_ENABLED": False,
        "SQLALCHEMY_DATABASE_URI": PG_URI,
    })
    _reset_pg_schema(application)
    return application


def _cleanup_pg_app(application):
    with application.app_context():
        db.session.remove()
        if MIGRATED_SCHEMA:
            _truncate_application_tables()
        else:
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


def _records_for(task_id):
    return list(
        db.session.scalars(db.select(ExpenseRecord).where(ExpenseRecord.task_id == task_id))
    )


def test_kan97_postgres_concurrent_checkin_retries_share_one_record(monkeypatch):
    monkeypatch.setattr(services, "today_vn", lambda: date(2026, 10, 31))
    application = _new_pg_app()
    try:
        for attempt in range(3):
            run_id = f"{uuid.uuid4().hex[:6]}{attempt}"
            data, task_id = _create_kan97_user_and_schedule(application, run_id)
            user_id = data["user"]
            key = f"kan97-retry-{run_id}"
            ready = Barrier(2, timeout=10)

            def worker():
                with application.app_context():
                    ready.wait()
                    services.checkin_task(
                        user_id,
                        task_id,
                        action="actual",
                        amount_raw="26000",
                        idempotency_key=key,
                    )
                    return services.get_submission(user_id, data["month"], key).id

            with ThreadPoolExecutor(max_workers=2) as pool:
                first, second = list(pool.map(lambda _: worker(), range(2)))

            assert first == second
            with application.app_context():
                records = _records_for(task_id)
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
        for attempt in range(3):
            run_id = f"{uuid.uuid4().hex[:6]}{attempt}"
            data, task_id = _create_kan97_user_and_schedule(application, run_id)
            user_id = data["user"]
            ready = Barrier(2, timeout=10)

            def run_action(action: str):
                with application.app_context():
                    ready.wait()
                    try:
                        if action == "actual":
                            services.checkin_task(
                                user_id,
                                task_id,
                                action="actual",
                                amount_raw="15000",
                                idempotency_key=f"kan97-race-{run_id}",
                            )
                        else:
                            services.checkin_task(user_id, task_id, action="no_expense")
                        return "ok"
                    except services.ExpenseConflict:
                        return "conflict"

            with ThreadPoolExecutor(max_workers=2) as pool:
                outcomes = list(pool.map(run_action, ["actual", "no_expense"]))

            # Both may succeed when the actual check-in arrives after NO_EXPENSE
            # committed (the explicit correction path); at most one may conflict.
            assert outcomes.count("ok") >= 1
            assert outcomes.count("conflict") <= 1
            with application.app_context():
                task = db.session.get(AssignedExpenseTask, task_id)
                records = _records_for(task_id)
                if task.task_status == "RECORDED":
                    assert len(records) == 1
                    assert records[0].amount == 15000
                else:
                    assert task.task_status == "NO_EXPENSE"
                    assert records == []
    finally:
        _cleanup_pg_app(application)


def test_kan97_postgres_no_expense_after_actual_is_rejected(monkeypatch):
    monkeypatch.setattr(services, "today_vn", lambda: date(2026, 10, 31))
    application = _new_pg_app()
    try:
        run_id = uuid.uuid4().hex[:8]
        data, task_id = _create_kan97_user_and_schedule(application, run_id)
        user_id = data["user"]

        with application.app_context():
            services.checkin_task(
                user_id, task_id, action="actual", amount_raw="15000",
                idempotency_key=f"kan97-det-{run_id}",
            )
            with pytest.raises(services.ExpenseConflict):
                services.checkin_task(user_id, task_id, action="no_expense")
            assert len(_records_for(task_id)) == 1
            assert db.session.get(AssignedExpenseTask, task_id).task_status == "RECORDED"
    finally:
        _cleanup_pg_app(application)


def test_kan97_postgres_actual_can_correct_no_expense(monkeypatch):
    monkeypatch.setattr(services, "today_vn", lambda: date(2026, 10, 31))
    application = _new_pg_app()
    try:
        run_id = uuid.uuid4().hex[:8]
        data, task_id = _create_kan97_user_and_schedule(application, run_id)
        user_id = data["user"]

        with application.app_context():
            services.checkin_task(user_id, task_id, action="no_expense")
            services.checkin_task(
                user_id, task_id, action="actual", amount_raw="15000",
                idempotency_key=f"kan97-correct-{run_id}",
            )
            assert len(_records_for(task_id)) == 1
            assert db.session.get(AssignedExpenseTask, task_id).task_status == "RECORDED"
    finally:
        _cleanup_pg_app(application)


def test_kan97_postgres_duplicate_rollback_and_dashboard_consistency(monkeypatch):
    monkeypatch.setattr(services, "today_vn", lambda: date(2026, 10, 31))
    application = _new_pg_app()
    try:
        run_id = uuid.uuid4().hex[:8]
        data, task_id = _create_kan97_user_and_schedule(application, run_id)
        user_id = data["user"]

        # Session 1: Create unexpected expense with idempotency key
        with application.app_context():
            created = services.create_unexpected_record(
                user_id,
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
                    user_id,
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
                user_id,
                task_id,
                action="actual",
                amount_raw="30000",
                idempotency_key=f"kan97-plan-{run_id}",
            )
            dash = dashboard_services.build_dashboard(user_id, data["month"])
            assert dash["spent"] == 75000

        with application.app_context():
            planned_rec = services.get_submission(user_id, data["month"], f"kan97-plan-{run_id}")
            services.delete_record(user_id, planned_rec.id)
            services.delete_record(user_id, record_id)

        with application.app_context():
            task = services.get_task(user_id, task_id)
            assert task.task_status == "PENDING"
            assert task.display_status == "UNRECORDED"
            dash_after = dashboard_services.build_dashboard(user_id, data["month"])
            assert dash_after["spent"] == 0
    finally:
        _cleanup_pg_app(application)


def test_kan97_postgres_concurrent_edit_and_delete_keep_ledger_consistent(monkeypatch):
    monkeypatch.setattr(services, "today_vn", lambda: date(2026, 10, 31))
    application = _new_pg_app()
    try:
        run_id = uuid.uuid4().hex[:8]
        data, _task_id = _create_kan97_user_and_schedule(application, run_id)
        user_id = data["user"]

        with application.app_context():
            created = services.create_unexpected_record(
                user_id,
                {
                    "budget_month_id": str(data["month"]),
                    "title": "Coffee",
                    "amount": "45000",
                    "expense_date": "2026-10-16",
                    "category": "Food",
                    "priority": "P1",
                    "idempotency_key": f"kan97-editdel-{run_id}",
                },
            )
            record_id = created.id

        ready = Barrier(2, timeout=10)

        def edit():
            with application.app_context():
                ready.wait()
                try:
                    services.update_record(
                        user_id,
                        record_id,
                        {
                            "amount": "99000",
                            "expense_date": "2026-10-16",
                            "category": "Food",
                            "title": "Coffee",
                        },
                    )
                    return "updated"
                except services.NotFoundError:
                    return "missing"

        def remove():
            with application.app_context():
                ready.wait()
                try:
                    services.delete_record(user_id, record_id)
                    return "deleted"
                except services.NotFoundError:
                    return "missing"

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(lambda action: action(), [edit, remove]))

        # Delete always wins the final state; the edit either applied first or
        # discovered the deleted row, but the ledger must never keep a ghost.
        assert "deleted" in outcomes
        with application.app_context():
            assert db.session.get(ExpenseRecord, record_id) is None
            assert db.session.scalar(db.select(db.func.count(ExpenseRecord.id))) == 0
            dash = dashboard_services.build_dashboard(user_id, data["month"])
            assert dash["spent"] == 0
    finally:
        _cleanup_pg_app(application)


def test_kan97_postgres_check_constraints_enforced(monkeypatch):
    monkeypatch.setattr(services, "today_vn", lambda: date(2026, 10, 31))
    application = _new_pg_app()
    try:
        run_id = uuid.uuid4().hex[:8]
        data, task_id = _create_kan97_user_and_schedule(application, run_id)
        user_id = data["user"]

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
