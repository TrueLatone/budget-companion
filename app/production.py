"""Production settings for a WSGI process behind an HTTPS ingress."""

import os
from pathlib import Path
import re

from flask import Flask
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from app.config import normalize_database_url


class ProductionFlask(Flask):
    def log_exception(self, exc_info):
        # Database errors and request values can contain sensitive information.
        self.logger.error("Unhandled request error (%s)", exc_info[0].__name__)


def configure_production(app):
    secret = os.environ.get("FLASK_SECRET_KEY", "")
    if len(secret.strip()) < 32:
        raise RuntimeError("Set FLASK_SECRET_KEY to a random value of at least 32 characters.")

    try:
        database = make_url(normalize_database_url(os.environ.get("DATABASE_URL", "")))
        valid = (
            database.drivername == "postgresql+psycopg"
            and database.host and database.database and database.username and database.password
            and not database.query
            and not (database.host.endswith(".pooler.supabase.com") and database.port == 6543)
        )
    except (ArgumentError, ValueError):
        valid = False
    if not valid:
        raise RuntimeError(
            "Set DATABASE_URL to a PostgreSQL direct or session connection URI with credentials "
            "and without query parameters."
        )

    cert_path = os.environ.get("DATABASE_SSL_ROOT_CERT", "")
    if not cert_path or not Path(cert_path).is_file():
        raise RuntimeError("Set DATABASE_SSL_ROOT_CERT to the readable PostgreSQL CA certificate file.")
    try:
        with open(cert_path, "rb") as certificate:
            if not certificate.read(1):
                raise OSError
    except OSError:
        raise RuntimeError("Set DATABASE_SSL_ROOT_CERT to the readable PostgreSQL CA certificate file.") from None

    hosts = os.environ.get("APP_TRUSTED_HOSTS") or os.environ.get("RENDER_EXTERNAL_HOSTNAME", "")
    trusted_hosts = [host.strip().lower() for host in hosts.split(",")]
    if not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)*", host)
               for host in trusted_hosts):
        raise RuntimeError("Set APP_TRUSTED_HOSTS to the exact HTTP hostnames, separated by commas.")

    app.config.update(
        DEBUG=False,
        TESTING=False,
        SECRET_KEY=secret,
        TRUSTED_HOSTS=trusted_hosts,
        PREFERRED_URL_SCHEME="https",
        SESSION_COOKIE_SECURE=True,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SQLALCHEMY_DATABASE_URI=database,
        SQLALCHEMY_ENGINE_OPTIONS={
            "pool_pre_ping": True,
            "pool_size": 2,
            "max_overflow": 0,
            "pool_timeout": 5,
            "pool_recycle": 900,
            "hide_parameters": True,
            "connect_args": {
                "connect_timeout": 5,
                "sslmode": "verify-full",
                "sslrootcert": cert_path,
                "gssencmode": "disable",
            },
        },
    )

    application = app.wsgi_app

    def behind_https_ingress(environ, start_response):
        # The configured ingress serves HTTPS. Ignore client-supplied scheme headers.
        environ["wsgi.url_scheme"] = "https"
        return application(environ, start_response)

    app.wsgi_app = behind_https_ingress
