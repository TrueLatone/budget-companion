"""Database isolation shared by the automated test entry points."""

from contextlib import contextmanager
from pathlib import Path
import re
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.engine import make_url

from app.config import normalize_database_url


class UnsafeTestDatabase(RuntimeError):
    """A test connection could not be confined to its disposable target."""


_LOOPBACK = {"127.0.0.1", "::1"}
_DATABASE_NAME = re.compile(r"budget_companion_test(?:_[a-z0-9_]+)?")
_IDENTITY = """
    SELECT current_database(), current_user, current_schema(), current_schemas(false),
           host(inet_server_addr()), host(inet_client_addr()), inet_server_port()
"""


def postgres_test_url(value, variable):
    try:
        url = make_url(normalize_database_url(value))
        valid = (
            url.drivername == "postgresql+psycopg"
            and url.host in _LOOPBACK
            and url.port is not None and 0 < url.port <= 65535
            and url.username
            and url.database and len(url.database) <= 63 and _DATABASE_NAME.fullmatch(url.database)
            and not url.query
        )
    except (sa.exc.ArgumentError, ValueError):
        valid = False
    if not valid:
        raise UnsafeTestDatabase(
            f"{variable} must specify a disposable PostgreSQL database named "
            "budget_companion_test or budget_companion_test_<suffix>, with a user, "
            "numeric loopback host, explicit port and no URL query parameters."
        )
    return url


def postgres_test_options(url, schema):
    return {
        "hostaddr": url.host,
        "connect_timeout": 5,
        "options": f"-csearch_path={schema}",
    }


def _verify_postgres_identity(identity, url, schema):
    database, user, actual_schema, search_path, server, client, port = identity
    if (
        (database, user, actual_schema, search_path, port)
        != (url.database, url.username, schema, [schema], url.port)
        or server != url.host
        or client not in _LOOPBACK
    ):
        raise UnsafeTestDatabase("PostgreSQL test connection has an unexpected database, role, schema, or endpoint.")


def _owned_schema_oid(connection, schema):
    return connection.execute(sa.text(
        "SELECT oid FROM pg_catalog.pg_namespace "
        "WHERE nspname = :schema AND nspowner = current_user::regrole"
    ), {"schema": schema}).scalar_one_or_none()


@contextmanager
def disposable_postgres_schema(url):
    """Create a private namespace for one fixture and drop only that namespace."""
    url = postgres_test_url(url.render_as_string(hide_password=False), "PostgreSQL test URL")
    schema = f"bc_test_{uuid4().hex}"
    engine = sa.create_engine(url, connect_args=postgres_test_options(url, "pg_catalog"))
    try:
        try:
            with engine.begin() as connection:
                _verify_postgres_identity(connection.exec_driver_sql(_IDENTITY).one(), url, "pg_catalog")
                connection.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
                schema_oid = _owned_schema_oid(connection, schema)
                if schema_oid is None:
                    raise UnsafeTestDatabase("The disposable PostgreSQL schema has an unexpected owner.")
        except sa.exc.SQLAlchemyError:
            raise UnsafeTestDatabase("Could not initialize the disposable PostgreSQL schema.") from None

        try:
            yield schema, schema_oid
        finally:
            with engine.begin() as connection:
                _verify_postgres_identity(connection.exec_driver_sql(_IDENTITY).one(), url, "pg_catalog")
                if _owned_schema_oid(connection, schema) != schema_oid:
                    raise UnsafeTestDatabase("The disposable PostgreSQL schema changed before cleanup.")
                connection.exec_driver_sql(f'DROP SCHEMA "{schema}" CASCADE')
    finally:
        engine.dispose()


def guard_postgres_test_engine(engine, url, schema, schema_oid):
    """Verify each connection used by the ORM, Alembic, and concurrent workers."""
    @sa.event.listens_for(engine, "checkout")
    def verify(connection, _record, _proxy):
        try:
            with connection.cursor() as cursor:
                cursor.execute(_IDENTITY)
                _verify_postgres_identity(cursor.fetchone(), url, schema)
                cursor.execute(
                    "SELECT oid FROM pg_catalog.pg_namespace "
                    "WHERE nspname = %s AND nspowner = current_user::regrole", (schema,)
                )
                if cursor.fetchone() != (schema_oid,):
                    raise UnsafeTestDatabase("The PostgreSQL fixture schema changed or has an unexpected owner.")
        finally:
            connection.rollback()


def guard_sqlite_test_engine(engine, path=None):
    """Confine resets to in-memory SQLite or to the exact fixture file."""
    if engine.dialect.name != "sqlite":
        raise UnsafeTestDatabase("This test fixture requires disposable SQLite.")
    expected = Path(path).resolve() if path else None

    @sa.event.listens_for(engine, "checkout")
    def verify(connection, _record, _proxy):
        databases = {
            name: Path(filename).resolve() if filename else None
            for _, name, filename in connection.execute("PRAGMA database_list").fetchall()
            if name != "temp"
        }
        if databases != {"main": expected}:
            raise UnsafeTestDatabase("SQLite connection does not match the disposable fixture.")
