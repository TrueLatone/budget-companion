"""Inspect the approved staging database or apply its first reviewed migration."""

import argparse
from getpass import GetPassWarning, getpass
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import warnings

import psycopg
from sqlalchemy import URL

from app import models  # Register the exact application tables.
from app.extensions import db


PROJECT_NAME = "budget-companion-staging"
HEAD = "19a01e000005"
ROLES = {"owner": "postgres", "migrator": "bc_migrator", "runtime": "bc_runtime"}
TABLES = sorted(db.metadata.tables)
RELATIONS = TABLES + ["alembic_version"]
DML = {"SELECT", "INSERT", "UPDATE", "DELETE"}


class StagingError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise StagingError(message)


def settings(path, confirmed_ref):
    with path.open(encoding="utf-8-sig") as file:
        config = json.load(file)
    project = config.get("project_ref", "")
    host = config.get("pooler_hostname", "")
    require(config.get("project_name") == PROJECT_NAME and re.fullmatch("[a-z0-9]{20}", project)
            and project == confirmed_ref, "Use the separately verified staging project reference in both places.")
    require(re.fullmatch(r"aws-[0-9]+-[a-z0-9-]+\.pooler\.supabase\.com", host),
            "Copy the shared Session pooler hostname from the staging dashboard Connect panel.")
    certificate = (path.parent / config["ca_file"]).resolve(strict=True)
    require(certificate.is_file(), "Save the staging PostgreSQL CA to the configured file.")
    return project, host, certificate


def inspect(connection, role, *, require_runtime_grants=True):
    identity = connection.execute("""
        SELECT current_database(), current_user, session_user, current_schema(), ssl, version
        FROM pg_stat_ssl WHERE pid = pg_backend_pid()
    """).fetchone()
    require(identity and identity[:5] == ("postgres", role, role, "public", True) and identity[5],
            "Connected database, login role, default schema or pooler-to-database TLS does not match.")
    print(f"Verified PostgreSQL database and public schema for role {role}. Backend TLS is active.")

    flags = connection.execute("""
        SELECT rolcanlogin, rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls,
               EXISTS (SELECT 1 FROM pg_auth_members WHERE member = r.oid),
               has_schema_privilege(current_user, 'public', 'USAGE'),
               has_schema_privilege(current_user, 'public', 'CREATE')
        FROM pg_roles r WHERE r.rolname = current_user
    """).fetchone()
    if role != ROLES["owner"]:
        require(flags == (True, False, False, True, role == ROLES["migrator"]),
                "Unexpected role attributes, memberships or public schema privileges.")

    defaults = connection.execute("""
        SELECT coalesce(n.nspname, 'global'),
               d.defaclobjtype, coalesce(r.rolname, 'PUBLIC'), a.privilege_type, a.is_grantable
        FROM pg_default_acl d
        LEFT JOIN pg_namespace n ON n.oid = d.defaclnamespace
        CROSS JOIN LATERAL aclexplode(d.defaclacl) a
        LEFT JOIN pg_roles r ON r.oid = a.grantee
        WHERE d.defaclrole = current_user::regrole AND (d.defaclnamespace = 0 OR n.nspname = 'public')
            AND d.defaclobjtype IN ('r', 'S')
        ORDER BY 1, 2, 3, 4
    """).fetchall()
    print(f"Explicit table and sequence default ACL entries for {role}: {len(defaults)}")
    for scope, kind, grantee, privilege, grantable in defaults:
        print(f"  {scope} {kind} {grantee} {privilege} grantable={grantable}")
    if role == ROLES["migrator"]:
        require(all(entry[2] == role for entry in defaults),
                "Migration owner has table or sequence default grants for other roles. Review before proceeding.")

    relations = dict(connection.execute("""
        SELECT c.relname, pg_get_userbyid(c.relowner)
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p') AND c.relname = ANY(%s)
    """, (RELATIONS,)).fetchall())
    print(f"Found {sum(table in relations for table in TABLES)} of {len(TABLES)} application tables.")
    if not relations:
        require(role != ROLES["runtime"], "Application tables are missing. Complete the migration before using Render.")
        return relations
    require(set(relations) == set(RELATIONS) and set(relations.values()) == {ROLES["migrator"]},
            "The application tables and Alembic table must all be present and owned by the migration role.")

    sequences = connection.execute("""
        SELECT DISTINCT s.relname
        FROM pg_class s JOIN pg_depend d ON d.objid = s.oid AND d.classid = 'pg_class'::regclass
        JOIN pg_class t ON d.refobjid = t.oid AND d.refclassid = 'pg_class'::regclass
        JOIN pg_namespace n ON n.oid = t.relnamespace
        WHERE s.relkind = 'S' AND n.nspname = 'public' AND t.relname = ANY(%s) AND d.deptype IN ('a', 'i')
    """, (TABLES,)).fetchall()
    require(not sequences, "Unexpected application-owned sequences need a separate privilege review.")
    print("No application-owned sequences were found.")

    grants = connection.execute("""
        SELECT principal, c.relname, capability, grantable
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        CROSS JOIN (
            SELECT 'public' AS principal
            UNION ALL
            SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated', 'service_role', 'authenticator', %s)
        ) principals
        CROSS JOIN (VALUES ('SELECT'), ('INSERT'), ('UPDATE'), ('DELETE'), ('TRUNCATE'), ('TRIGGER'), ('REFERENCES'))
            privileges(capability)
        CROSS JOIN (VALUES (false), (true)) grant_options(grantable)
        WHERE n.nspname = 'public' AND c.relname = ANY(%s)
          AND has_table_privilege(principal, c.oid,
              capability || CASE WHEN grantable THEN ' WITH GRANT OPTION' ELSE '' END)
    """, (ROLES["runtime"], RELATIONS)).fetchall()
    require(all(principal == ROLES["runtime"] and table in TABLES and capability in DML and not grantable
                for principal, table, capability, grantable in grants),
            "Application tables have unexpected effective grants. Inspect the exact staging grants before using Render.")
    print("No effective table grants to PUBLIC or the managed API roles were found.")
    if require_runtime_grants:
        require(len(grants) == len(TABLES) * len(DML), "Runtime role needs exactly the four DML grants on each application table.")
        print("Runtime grants match the application table allowlist with no grant option or Alembic access.")
    return relations


def migrate(connection, child_env):
    require(connection.execute("SELECT pg_try_advisory_lock(9400005)").fetchone()[0],
            "Another KAN-94 migration is in progress. Retry inspection after it completes.")
    require(not inspect(connection, ROLES["migrator"]),
            "The first-migration command requires an empty application catalog. Inspect the existing revision.")
    for command, expected in (
        ("heads", HEAD), ("current", ""), ("upgrade", None),
        ("current", HEAD), ("check", "No new upgrade operations detected."),
    ):
        result = subprocess.run([sys.executable, "-m", "flask", "--app", "wsgi:app", "db", command],
                                env=child_env, capture_output=True, text=True)
        require(result.returncode == 0, f"flask db {command} failed. Inspect revision and catalog before retrying.")
        if expected is not None:
            observed = result.stdout.strip()
            require(expected in observed if expected else not observed,
                    f"Unexpected output from flask db {command}. Inspect revision before continuing.")
        print(f"flask db {command} passed.")
    inspect(connection, ROLES["migrator"], require_runtime_grants=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--confirm-project", required=True, help="Verified staging reference from the dashboard")
    parser.add_argument("action", choices=("inspect", "migrate"))
    parser.add_argument("--role", choices=ROLES, default="migrator")
    args = parser.parse_args()
    if args.action == "migrate" and args.role != "migrator":
        parser.error("Migrations require the dedicated migration role.")
    try:
        project, host, certificate = settings(args.config, args.confirm_project)
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            password = getpass(f"Staging {args.role} password: ")
        require(password, "Supply the database password in the prompt.")
        role = ROLES[args.role]
        login = f"{role}.{project}"
        # Prevent inherited libpq configuration from steering the target, TLS or search path.
        for key in tuple(os.environ):
            if key.upper().startswith("PG"):
                os.environ.pop(key)
        with psycopg.connect(host=host, port=5432, dbname="postgres", user=login, password=password,
                             sslmode="verify-full", sslrootcert=str(certificate), gssencmode="disable",
                             connect_timeout=5, autocommit=True) as connection:
            if args.action == "inspect":
                relations = inspect(connection, role, require_runtime_grants=args.role == "runtime")
                if relations and args.role != "runtime":
                    revision = connection.execute("SELECT version_num FROM public.alembic_version").fetchall()
                    require(revision == [(HEAD,)], "The deployed database revision does not match the reviewed Alembic head.")
                    print(f"Verified Alembic head {HEAD}.")
            else:
                uri = URL.create("postgresql+psycopg", username=login, password=password, host=host,
                                 port=5432, database="postgres")
                env = dict(os.environ, DATABASE_URL=uri.render_as_string(hide_password=False),
                           DATABASE_SSL_ROOT_CERT=str(certificate), FLASK_SECRET_KEY=secrets.token_hex(32),
                           APP_TRUSTED_HOSTS="kan94-migrations.invalid", FLASK_SKIP_DOTENV="1", FLASK_DEBUG="0")
                migrate(connection, env)
    except StagingError as error:
        print(str(error), file=sys.stderr)
        return 1
    except (KeyError, TypeError, ValueError, OSError, GetPassWarning, psycopg.Error) as error:
        print(f"Staging command failed ({type(error).__name__}). Check the config, TLS or login without displaying secrets.",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
