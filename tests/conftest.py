import os
from contextlib import contextmanager, nullcontext

# Set these before any app or config import during pytest collection.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["PYTHON_DOTENV_DISABLED"] = "1"

import pytest
from flask_migrate import upgrade
from sqlalchemy import URL

from app import create_app
from app.extensions import db
from tools.database_safety import (
    UnsafeTestDatabase,
    disposable_postgres_schema,
    guard_postgres_test_engine,
    guard_sqlite_test_engine,
    postgres_test_options,
    postgres_test_url,
)


def pytest_configure(config):
    runtime = os.environ.get("TEST_DATABASE_URL")
    migrations = os.environ.get("TEST_MIGRATION_DATABASE_URL")
    mode = os.environ.get("TEST_SCHEMA_MODE", "create")
    try:
        config.postgres_test_url = postgres_test_url(runtime, "TEST_DATABASE_URL") if runtime else None
        config.postgres_migration_url = (
            postgres_test_url(migrations, "TEST_MIGRATION_DATABASE_URL") if migrations else None
        )
        if migrations and (
            not runtime or config.postgres_test_url.database == config.postgres_migration_url.database
        ):
            raise UnsafeTestDatabase(
                "TEST_MIGRATION_DATABASE_URL requires TEST_DATABASE_URL and a separately named test database."
            )
        if mode not in {"create", "migrated"} or (mode == "migrated" and not runtime):
            raise UnsafeTestDatabase("Use TEST_SCHEMA_MODE=create or set TEST_DATABASE_URL for migrated mode.")
    except UnsafeTestDatabase as error:
        raise pytest.UsageError(str(error)) from None


@contextmanager
def isolated_app(url=None, *, sqlite_path=None):
    schema_context = disposable_postgres_schema(url) if url else nullcontext((None, None))
    with schema_context as (schema, schema_oid):
        connect_args = postgres_test_options(url, schema) if url else {}
        application = create_app({
            "TESTING": True,
            "SECRET_KEY": "unit-test-only",
            "SQLALCHEMY_DATABASE_URI": url or URL.create("sqlite", database=str(sqlite_path) if sqlite_path else None),
            "SQLALCHEMY_ENGINE_OPTIONS": {"connect_args": connect_args, "pool_pre_ping": True},
            "WTF_CSRF_ENABLED": False,
        })
        with application.app_context():
            engine = db.engine
            if url:
                guard_postgres_test_engine(engine, url, schema, schema_oid)
            else:
                guard_sqlite_test_engine(engine, sqlite_path)
        try:
            yield application
        finally:
            engine.dispose()


@pytest.fixture()
def test_app_factory():
    return isolated_app


@pytest.fixture()
def app(pytestconfig):
    url = pytestconfig.postgres_test_url
    with isolated_app(url) as application:
        with application.app_context():
            if url and os.environ.get("TEST_SCHEMA_MODE") == "migrated":
                upgrade()
            else:
                db.create_all()
        yield application


@pytest.fixture()
def client(app):
    return app.test_client()
