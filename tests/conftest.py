import os

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app import create_app
from app.config import normalize_database_url
from app.extensions import db


def _database_uri():
    return normalize_database_url(os.getenv("TEST_DATABASE_URL", "sqlite://"))


def _is_postgres(uri):
    return uri.startswith("postgresql")


def _guard_destructive_reset(uri):
    """Refuse to wipe a PostgreSQL database that is not clearly a test target."""
    if not _is_postgres(uri) or os.getenv("ALLOW_NON_TEST_DATABASE") == "1":
        return
    database = (make_url(uri).database or "").lower()
    if "test" not in database:
        pytest.exit(
            f"Refusing to reset PostgreSQL database {database!r}: TEST_DATABASE_URL "
            "must name a test database, or set ALLOW_NON_TEST_DATABASE=1.",
            returncode=1,
        )


def _schema_mode(uri):
    if _is_postgres(uri) and os.getenv("TEST_SCHEMA_MODE", "create").strip().lower() == "migrated":
        return "migrated"
    return "create"


def _truncate_application_tables():
    """Clear application rows while preserving the Alembic-managed schema."""
    tables = ", ".join(f'"{table.name}"' for table in db.metadata.sorted_tables)
    if tables:
        db.session.execute(text(f"TRUNCATE TABLE {tables} RESTART IDENTITY CASCADE"))
        db.session.commit()


_MIGRATED_SCHEMAS = set()


def _ensure_migrated_schema():
    """Bring the configured test schema to head once per pytest session."""
    from flask_migrate import upgrade

    key = os.getenv("TEST_DATABASE_URL", "")
    if key in _MIGRATED_SCHEMAS:
        return
    upgrade()
    _MIGRATED_SCHEMAS.add(key)


@pytest.fixture()
def app():
    db_uri = _database_uri()
    _guard_destructive_reset(db_uri)
    mode = _schema_mode(db_uri)
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "unit-test-only",
        "SQLALCHEMY_DATABASE_URI": db_uri,
        "WTF_CSRF_ENABLED": False,
    })
    with app.app_context():
        if mode == "migrated":
            _ensure_migrated_schema()
            _truncate_application_tables()
        else:
            if _is_postgres(db_uri):
                db.drop_all()
            db.create_all()
    yield app
    with app.app_context():
        db.session.remove()
        if mode == "migrated":
            _truncate_application_tables()
        else:
            db.drop_all()
        db.engine.dispose()


@pytest.fixture()
def client(app):
    return app.test_client()
