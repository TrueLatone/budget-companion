"""Regression checks for the database safety boundary."""

from contextlib import nullcontext
import os
from unittest.mock import Mock

import pytest
import sqlalchemy as sa

from app.config import Config
from tools import database_safety as safety


LOCAL = "postgresql://tester@127.0.0.1:55497/budget_companion_test_runtime"
SCHEMA = "bc_test_owned"
DATABASE = "budget_companion_test_runtime"


@pytest.mark.parametrize(("variable", "value"), [
    ("TEST_DATABASE_URL", "postgresql://tester:synthetic@db.project.supabase.co:5432/budget_companion_test_runtime"),
    ("TEST_MIGRATION_DATABASE_URL", "postgresql://tester:synthetic@pooler.supabase.com:6543/budget_companion_test_migration"),
    ("TEST_DATABASE_URL", LOCAL.replace("127.0.0.1", "localhost")),
    ("TEST_DATABASE_URL", LOCAL.replace(":55497", "")),
    ("TEST_DATABASE_URL", LOCAL.replace(DATABASE, "customer_test_data")),
    ("TEST_DATABASE_URL", LOCAL + "?host=remote.example.com"),
    ("TEST_DATABASE_URL", LOCAL + "?hostaddr=192.0.2.10"),
    ("TEST_MIGRATION_DATABASE_URL", LOCAL + "?options=-csearch_path%3Dpublic"),
    ("TEST_MIGRATION_DATABASE_URL", "sqlite:///production.sqlite"),
    ("TEST_DATABASE_URL", "not a URL"),
])
def test_unsafe_targets_are_rejected_before_opening_a_connection(monkeypatch, variable, value):
    make_engine = Mock()
    monkeypatch.setattr(safety.sa, "create_engine", make_engine)
    monkeypatch.setenv("ALLOW_NON_TEST_DATABASE", "1")

    with pytest.raises(safety.UnsafeTestDatabase, match=variable) as error:
        safety.postgres_test_url(value, variable)

    make_engine.assert_not_called()
    assert value not in str(error.value)
    assert "synthetic" not in str(error.value)


@pytest.mark.parametrize("override", [
    {0: "postgres"},
    {1: "unapproved"},
    {2: "public", 3: ["public"]},
    {3: ["pg_catalog", "public"]},
    {4: "192.0.2.20"},
    {5: "192.0.2.30"},
    {6: 5432},
])
def test_identity_mismatch_prevents_schema_creation(monkeypatch, override):
    identity = [DATABASE, "tester", "pg_catalog", ["pg_catalog"], "127.0.0.1", "127.0.0.1", 55497]
    for index, value in override.items():
        identity[index] = value
    connection = Mock()
    connection.exec_driver_sql.return_value.one.return_value = identity
    engine = Mock()
    engine.begin.return_value = nullcontext(connection)
    monkeypatch.setattr(safety.sa, "create_engine", Mock(return_value=engine))

    with pytest.raises(safety.UnsafeTestDatabase, match="unexpected"):
        with safety.disposable_postgres_schema(sa.make_url(LOCAL).set(drivername="postgresql+psycopg")):
            pytest.fail("Unsafe connection reached fixture setup")

    connection.exec_driver_sql.assert_called_once_with(safety._IDENTITY)
    engine.dispose.assert_called_once()


def test_replaced_schema_is_never_dropped(monkeypatch):
    connection = Mock()
    connection.exec_driver_sql.return_value.one.return_value = (
        DATABASE, "tester", "pg_catalog", ["pg_catalog"], "127.0.0.1", "127.0.0.1", 55497,
    )
    connection.execute.return_value.scalar_one_or_none.side_effect = [101, 102]
    engine = Mock()
    engine.begin.side_effect = lambda: nullcontext(connection)
    monkeypatch.setattr(safety.sa, "create_engine", Mock(return_value=engine))

    url = safety.postgres_test_url(LOCAL, "TEST_DATABASE_URL")
    with pytest.raises(safety.UnsafeTestDatabase, match="changed before cleanup"):
        with safety.disposable_postgres_schema(url) as (schema, oid):
            assert oid == 101

    assert [call.args[0] for call in connection.exec_driver_sql.call_args_list] == [
        safety._IDENTITY, f'CREATE SCHEMA "{schema}"', safety._IDENTITY,
    ]


@pytest.mark.parametrize(("search_path", "owner"), [
    (["public"], (101,)),
    ([SCHEMA, "public"], (101,)),
    ([SCHEMA], (102,)),
])
def test_checkout_stops_destructive_sql_on_wrong_schema(monkeypatch, search_path, owner):
    cursor = Mock()
    cursor.fetchone.side_effect = [
        (DATABASE, "tester", search_path[0], search_path, "127.0.0.1", "127.0.0.1", 55497), owner,
    ]
    connection = Mock()
    connection.cursor.return_value = nullcontext(cursor)
    register = Mock(side_effect=lambda _engine, _event: lambda listener: listener)
    monkeypatch.setattr(safety.sa.event, "listens_for", register)
    registered = []
    register.side_effect = lambda _engine, _event: registered.append

    url = safety.postgres_test_url(LOCAL, "TEST_DATABASE_URL")
    safety.guard_postgres_test_engine(Mock(), url, SCHEMA, 101)
    with pytest.raises(safety.UnsafeTestDatabase, match="schema"):
        registered[0](connection, None, None)
        connection.execute("DROP TABLE expense_records")

    connection.execute.assert_not_called()
    connection.rollback.assert_called_once()


def test_sqlite_file_mismatch_prevents_fixture_ddl(tmp_path):
    other_path = tmp_path / "other.sqlite"
    engine = sa.create_engine(sa.URL.create("sqlite", database=str(other_path)))
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE canary (id integer)")
    safety.guard_sqlite_test_engine(engine, tmp_path / "fixture.sqlite")

    try:
        with pytest.raises(safety.UnsafeTestDatabase, match="disposable fixture"):
            with engine.begin() as connection:
                connection.exec_driver_sql("DROP TABLE canary")
        with sa.create_engine(sa.URL.create("sqlite", database=str(other_path))).connect() as connection:
            assert sa.inspect(connection).has_table("canary")
    finally:
        engine.dispose()


def test_pytest_forces_sqlite_and_disables_dotenv():
    assert os.environ["DATABASE_URL"] == Config.SQLALCHEMY_DATABASE_URI == "sqlite://"
    assert os.environ["PYTHON_DOTENV_DISABLED"] == "1"
