"""Inspect a configured Supabase endpoint or run scoped PostgreSQL acceptance."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import logging
import os
from pathlib import Path
import re
import socket
import sys
from traceback import extract_tb
from uuid import uuid4
from xml.etree import ElementTree as XML

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from dotenv import dotenv_values
import sqlalchemy as sa

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from app import create_app
from app.config import normalize_database_url
from app.extensions import db


HEAD = "19a01e000005"
PREVIOUS = "19a01e000004"
DATA_API_TABLE_OPERATIONS = {"SELECT", "INSERT", "UPDATE", "DELETE"}


class Blocked(Exception):
    """A fixed explanatory message that is safe to publish."""


def safe_reason(error):
    if isinstance(error, Blocked):
        return str(error)
    if isinstance(error, socket.gaierror):
        return f"System DNS resolution failed (socket code {error.errno})."
    if isinstance(error, (OSError, sa.exc.OperationalError)):
        message = str(error).lower()
        for tokens, label in (
            (("could not translate", "getaddrinfo", "name or service not known"), "DNS resolution failed"),
            (("network is unreachable", "10051", "10065", "no route"), "network route unavailable"),
            (("timeout", "timed out"), "network or statement timeout"),
            (("certificate", "root.crt"), "TLS certificate or hostname verification failed"),
            (("authentication failed", "tenant or user not found"), "database authentication rejected"),
        ):
            if any(token in message for token in tokens):
                return label
    sqlstate = getattr(getattr(error, "orig", error), "sqlstate", None)
    frames = extract_tb(getattr(error, "__traceback__", None))
    location = f" at {Path(frames[-1].filename).name}:{frames[-1].lineno}" if frames else ""
    return type(error).__name__ + (f" (SQLSTATE {sqlstate})" if sqlstate else "") + location


def target(args):
    if args.local_port is not None:
        if not args.local_db or not re.fullmatch(r"kan93_[a-z0-9_]+", args.local_db):
            raise Blocked("Local mode requires a dedicated database name beginning with kan93_.")
        url = sa.URL.create("postgresql+psycopg", username="kan92", host="127.0.0.1",
                            port=args.local_port, database=args.local_db)
        return url, {"environment": "local PostgreSQL", "mode": "loopback direct", "tls": "local only"}

    raw = dotenv_values(ROOT / ".env").get("DATABASE_URL")
    if not raw:
        raise Blocked("DATABASE_URL is missing from the local dotenv file.")
    try:
        url = sa.make_url(normalize_database_url(raw))
    except (ValueError, sa.exc.ArgumentError):
        raise Blocked("DATABASE_URL is not a valid SQLAlchemy connection URL.") from None
    host = url.host or ""
    direct = re.fullmatch(r"db\.([a-z0-9]{20})\.supabase\.co", host)
    pooler = re.fullmatch(r"[a-z0-9.-]+\.pooler\.supabase\.com", host)
    tenant = re.fullmatch(r"[^.]+\.([a-z0-9]{20})", url.username or "")
    if (url.drivername != "postgresql+psycopg" or url.port not in (None, 5432) or not url.database
            or not url.password or not (direct or (pooler and tenant))):
        raise Blocked("Use the configured Supabase direct connection or session pooler on port 5432.")
    if url.query.keys() - {"sslmode", "sslrootcert", "connect_timeout"}:
        raise Blocked("Unexpected connection options could change the target or session parameters.")
    project_ref = (direct or tenant).group(1)
    fingerprint = sha256(f"{project_ref}/{url.database}".encode()).hexdigest()[:16]
    details = {
        "environment": "Supabase", "mode": "direct" if direct else "session pooler",
        "target_fingerprint": fingerprint,
        "configured_sslmode": (url.query.get("sslmode", "unset") if url.query.get("sslmode", "unset")
                               in {"disable", "allow", "prefer", "require", "verify-ca", "verify-full", "unset"} else "invalid"),
        "tls": "verify-full requested; connection unverified",
    }
    return url.update_query_dict({"sslmode": "verify-full", "connect_timeout": "7",
                                  "sslrootcert": args.ca_file or url.query.get("sslrootcert", "system")}), details


def application(url, secret_key):
    return create_app({
        "TESTING": True, "SECRET_KEY": secret_key, "SQLALCHEMY_DATABASE_URI": url,
        "SQLALCHEMY_ENGINE_OPTIONS": {"pool_pre_ping": True, "hide_parameters": True, "pool_size": 1},
        "SESSION_COOKIE_SECURE": False, "WTF_CSRF_ENABLED": True,
        "SMTP_HOST": "127.0.0.1", "SMTP_PORT": 1025, "SMTP_SECURITY": "plain",
        "SMTP_FROM": "kan93@example.test", "SMTP_USERNAME": None, "SMTP_PASSWORD": None,
    })


def inspect_target(app, report):
    """Use a read-only transaction even when the operator requests execution."""
    with app.app_context(), db.engine.connect() as conn:
        conn.exec_driver_sql("SET TRANSACTION READ ONLY")
        version, name, schema, login, ssl = conn.execute(sa.text("""
            SELECT current_setting('server_version'), current_database(), current_schema(), current_user,
                   (SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid())
        """)).one()
        if name != db.engine.url.database or schema != "public":
            raise Blocked("The database identity or active schema differed from the authorized connection target.")
        report.update(postgresql_version=version, database_name_verified=True, schema="public",
                      role_kind="postgres admin" if login == "postgres" else "non-postgres login",
                      backend_tls=ssl)
        if report["environment"] == "Supabase":
            assert db.engine.url.query["sslmode"] == "verify-full"
            report["tls"] = "client hostname and certificate verified with verify-full"
        inspector = sa.inspect(conn)
        public = set(inspector.get_table_names(schema="public"))
        extension_tables = set(conn.scalars(sa.text("""
            SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            JOIN pg_depend d ON d.classid = 'pg_class'::regclass AND d.objid = c.oid
            WHERE n.nspname = 'public' AND d.deptype = 'e'
        """)))
        expected = set(db.metadata.tables)
        revision = MigrationContext.configure(conn).get_current_heads()
        unknown = public - expected - extension_tables - {"alembic_version"}
        report.update(initial_revisions=list(revision), application_tables=sorted(public & expected),
                      other_public_table_count=len(unknown), extension_public_table_count=len(extension_tables))
        if unknown:
            raise Blocked("Unrecognized public tables are present. The harness cannot establish test isolation.")
        if (not revision and public & expected) or revision not in ((), (PREVIOUS,), (HEAD,)):
            raise Blocked("The existing application schema has an unexpected migration state.")
        for table in sorted(public & expected):
            # Allow-listed model table names only. Read boolean presence, never somebody's rows.
            col = ' WHERE user_id IS NOT NULL' if table == 'expense_categories' else ''
            if conn.exec_driver_sql(f'SELECT EXISTS (SELECT 1 FROM public."{table}"{col})').scalar_one():
                raise Blocked("Application records already exist. Use an empty authorized test database for this harness.")
        if inspector.has_table("users", schema="auth") and conn.exec_driver_sql(
                "SELECT EXISTS (SELECT 1 FROM auth.users)").scalar_one():
            raise Blocked("Supabase Auth records are present. The harness cannot establish test isolation.")
        report["isolation"] = "application tables empty apart from built-in categories; no Auth users found"
        roles = list(conn.scalars(sa.text("SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated') ORDER BY rolname")))
        report["data_api_roles"] = roles
        default_grants = conn.execute(sa.text("""
            SELECT DISTINCT r.rolname, acl.privilege_type
            FROM pg_default_acl d CROSS JOIN LATERAL aclexplode(d.defaclacl) acl
            JOIN pg_roles r ON r.rolname IN ('anon','authenticated')
            WHERE d.defaclrole = current_user::regrole AND d.defaclobjtype = 'r'
              AND d.defaclnamespace IN (0, 'public'::regnamespace)
              AND CASE WHEN acl.grantee = 0 THEN true ELSE pg_has_role(r.oid, acl.grantee, 'USAGE') END
            ORDER BY r.rolname, acl.privilege_type
        """)).all() if roles else []
        report["default_table_privileges"] = [{"role": role, "privilege": privilege}
                                              for role, privilege in default_grants]
        # Supabase's exposure toggle can retain SQL-only privileges such as
        # REFERENCES and TRIGGER. Report them without treating them as REST access.
        if any(privilege in DATA_API_TABLE_OPERATIONS for _, privilege in default_grants):
            raise Blocked("Default table grants can expose new tables to API roles. Review test-project grants before running migrations.")
    return revision


def schema_signature(app):
    with app.app_context(), db.engine.connect() as conn:
        inspector = sa.inspect(conn)
        tables = set(inspector.get_table_names(schema="public")) & set(db.metadata.tables)
        inventory = {
            name: [inspector.get_columns(name), inspector.get_pk_constraint(name),
                   inspector.get_foreign_keys(name), inspector.get_unique_constraints(name),
                   inspector.get_check_constraints(name), inspector.get_indexes(name)]
            for name in sorted(tables)
        }
        return sha256(json.dumps(inventory, sort_keys=True, default=str).encode()).hexdigest()


def migrate_and_validate(app, initial, report, directory):
    runner = app.test_cli_runner()
    os.chdir(ROOT)
    commands = ((["heads"], HEAD), (["current"], initial[0] if initial else None),
                (["upgrade"], None), (["current"], HEAD), (["upgrade"], None), (["current"], HEAD))
    for args, expected in commands[:4]:
        run_migration_command(runner, app, args, expected)
    first_signature = schema_signature(app)
    for args, expected in commands[4:]:
        run_migration_command(runner, app, args, expected)
    assert schema_signature(app) == first_signature
    report["repeat_upgrade_schema_unchanged"] = True

    validate_schema(app, initial, report, directory)


def run_migration_command(runner, app, args, expected):
    outcome = runner.invoke(args=["db", *args])
    if outcome.exit_code:
        raise Blocked(f"Flask-Migrate {' '.join(args)} failed: {safe_reason(outcome.exception)}")
    if args == ["heads"]:
        assert ScriptDirectory(str(ROOT / "migrations")).get_heads() == [expected]
    if args == ["current"]:
        with app.app_context(), db.engine.connect() as conn:
            assert MigrationContext.configure(conn).get_current_heads() == ((expected,) if expected else ())
    print(f"ALEMBIC db {' '.join(args)}: PASS" + (f" ({expected})" if expected else ""), flush=True)


def validate_schema(app, initial, report, directory):
    with app.app_context(), db.engine.connect() as conn:
        metadata = db.metadata
        actual = sa.inspect(conn)
        expected = set(metadata.tables)
        assert expected <= set(actual.get_table_names(schema="public"))
        revision = MigrationContext.configure(conn).get_current_heads()
        assert revision == (HEAD,)
        context = MigrationContext.configure(conn, opts={
            "compare_type": True, "compare_server_default": True,
            "include_name": lambda name, kind, _: kind != "table" or name in expected,
        })
        # PostgreSQL deparses SQL-standard trim as TRIM(BOTH FROM column).
        # Compare both partial expression indexes explicitly before removing that
        # specific autogenerate representation difference.
        equivalent_indexes = set()
        model_indexes = {idx.name: idx for idx in metadata.tables["expense_categories"].indexes}
        for index in actual.get_indexes("expense_categories"):
            name = index["name"]
            if name not in {"uq_expense_categories_owned_name", "uq_expense_categories_builtin_name"}:
                continue
            model = model_indexes[name]

            def normalize(expression):
                return re.sub(r"\s+", "", str(expression).casefold()).replace("expense_categories.", "").replace(
                    "trim(bothfromcategory_name)", "trim(category_name)")

            assert [normalize(x) for x in index["expressions"]] == [normalize(x) for x in model.expressions]
            assert index["unique"] and model.unique
            assert normalize(index["dialect_options"]["postgresql_where"]).strip("()") == normalize(
                model.dialect_options["postgresql"]["where"]).strip("()")
            equivalent_indexes.add(name)
        assert len(equivalent_indexes) == 2
        differences = [diff for diff in compare_metadata(context, metadata)
                       if not (diff[0] in ("add_index", "remove_index") and diff[1].name in equivalent_indexes)]
        if differences:
            for diff in differences:
                if diff[0] in ("add_index", "remove_index") and diff[1].table.name in expected:
                    print("Comparison index", diff[0], diff[1].name,
                          [str(expression) for expression in diff[1].expressions], flush=True)
                else:
                    print("Schema difference type:", diff[0], flush=True)
            raise Blocked("Alembic comparison found schema differences. Review the categorized differences.")

        inventory = {}
        names = conn.dialect.identifier_preparer
        for name in sorted(expected):
            table = metadata.tables[name]
            key = actual.get_pk_constraint(name)["constrained_columns"]
            assert key == [column.name for column in table.primary_key]
            checks = actual.get_check_constraints(name)
            expected_names = {names.format_constraint(c, _alembic_quote=False)
                              for c in table.constraints if isinstance(c, sa.CheckConstraint)}
            found_names = {c["name"] for c in checks}
            if expected_names != found_names:
                print(f"CHECK names differ for {name}: model={sorted(expected_names)}, database={sorted(found_names)}")
                raise AssertionError("Check constraint inventory mismatch")
            for foreign in actual.get_foreign_keys(name):
                matching = [constraint for constraint in table.foreign_key_constraints
                            if [column.name for column in constraint.columns] == foreign["constrained_columns"]]
                assert len(matching) == 1 and matching[0].referred_table.name == foreign["referred_table"]
                assert (matching[0].ondelete or "NO ACTION") == foreign["options"].get("ondelete", "NO ACTION")
            table_columns = actual.get_columns(name)
            inventory[name] = {
                "columns": [{"name": c["name"], "type": str(c["type"]), "nullable": c["nullable"],
                             "default": c["default"]} for c in table_columns],
                "primary_key": key, "checks": checks, "foreign_keys": actual.get_foreign_keys(name),
                "unique_constraints": actual.get_unique_constraints(name), "indexes": actual.get_indexes(name),
            }
        assert inventory["payment_reminder_deliveries"]["primary_key"] == ["task_id", "reminder_date"]
        privileges = []
        for role in report["data_api_roles"]:
            for name in sorted(expected):
                writable = [permission for permission in ("SELECT", "INSERT", "UPDATE", "DELETE")
                            if conn.scalar(sa.text("SELECT has_table_privilege(:role, :table, :permission)"),
                                           {"role": role, "table": f"public.{name}", "permission": permission})]
                if writable:
                    privileges.append({"role": role, "table": name, "privileges": writable})
        report.update(revision=revision[0], application_tables=sorted(expected), schema_diff_count=0,
                      data_api_grants=privileges, migration_path="fresh" if not initial else f"from {initial[0]}")
        (directory / "schema-inventory.json").write_text(json.dumps(inventory, indent=2, default=str), encoding="utf-8")
        if privileges and report["environment"] == "Supabase":
            raise Blocked("API roles have application-table privileges. Confirm API exposure with the test owner before inserting fixtures.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--run", action="store_true", help="Run Alembic and insert scoped synthetic fixtures")
    parser.add_argument("--confirm-test-fingerprint", help="Confirm the authorized Supabase target printed in inspect mode")
    parser.add_argument("--local-port", type=int)
    parser.add_argument("--local-db")
    parser.add_argument("--ca-file", help="Local Supabase CA certificate path for verify-full")
    parser.add_argument("--chrome", type=Path, help="Optional browser executable for synthetic screenshots")
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    run_id = uuid4().hex[:12]
    report = {"run_id": run_id, "utc": datetime.now(timezone.utc).isoformat(), "cases": []}
    app = None
    os.environ["PYTHON_DOTENV_DISABLED"] = "1"
    # Flask-Migrate configures logging itself. The report captures only sanitized findings.
    logging.disable(logging.CRITICAL)
    try:
        url, details = target(args)
        report.update(details)
        print(json.dumps(details), flush=True)
        if args.run and args.local_port is None and args.confirm_test_fingerprint != details["target_fingerprint"]:
            raise Blocked("Explicit authorization for this test fingerprint is required before writes.")
        if args.local_port is None:
            socket.getaddrinfo(url.host, url.port or 5432, type=socket.SOCK_STREAM)
        secret = uuid4().hex
        app = application(url, secret)
        initial = inspect_target(app, report)
        if args.run:
            migrate_and_validate(app, initial, report, out)
            from cases import run_cases
            run_cases(app, url, secret, report, out, args.chrome)
        report["status"] = "PASS" if not any(case["status"] != "PASS" for case in report["cases"]) else "FAIL"
    except Exception as error:
        report["status"] = "BLOCKED" if isinstance(error, (Blocked, OSError, sa.exc.OperationalError)) else "FAIL"
        report["detail"] = safe_reason(error)
        print(f"{report['status']}: {report['detail']}", flush=True)
    finally:
        if app is not None:
            with app.app_context():
                db.engine.dispose()
        (out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        cases = report["cases"] or [{"id": "preflight", "status": report["status"], "detail": report.get("detail", "Read-only preflight passed")}]
        suite = XML.Element("testsuite", name=report.get("environment", "PostgreSQL"), tests=str(len(cases)))
        for result in cases:
            case = XML.SubElement(suite, "testcase", name=result["id"], classname="kan93.postgresql")
            if result["status"] != "PASS":
                tag = "failure" if result["status"] == "FAIL" else "skipped"
                XML.SubElement(case, tag, message=result["detail"])
        XML.ElementTree(suite).write(out / "junit.xml", encoding="utf-8", xml_declaration=True)
    return 0 if report["status"] == "PASS" else 2 if report["status"] == "BLOCKED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
