"""Startup and ingress behavior for the production entry point."""

import runpy

from flask import request
import pytest
from sqlalchemy.exc import OperationalError

from app import create_app
from app.extensions import db


@pytest.fixture
def production_environment(monkeypatch, tmp_path):
    certificate = tmp_path / "root.crt"
    certificate.write_text("placeholder used only to exercise configuration", encoding="utf-8")
    monkeypatch.setenv("FLASK_SECRET_KEY", "a" * 40)
    monkeypatch.setenv("DATABASE_URL", "postgresql://fixture:canary@db.example.com:5432/example")
    monkeypatch.setenv("DATABASE_SSL_ROOT_CERT", str(certificate))
    monkeypatch.setenv("APP_TRUSTED_HOSTS", "budget.example.com")
    monkeypatch.delenv("RENDER_EXTERNAL_HOSTNAME", raising=False)
    return certificate


@pytest.mark.parametrize(("variable", "value"), [
    ("FLASK_SECRET_KEY", None),
    ("FLASK_SECRET_KEY", "short"),
    ("DATABASE_URL", None),
    ("DATABASE_URL", "sqlite:///deployment.db"),
    ("DATABASE_URL", "postgresql:///local"),
    ("DATABASE_URL", "postgresql://fixture:canary@db.example.com/app?sslmode=disable"),
    ("DATABASE_URL", "postgresql://fixture:canary@region.pooler.supabase.com:6543/app"),
    ("DATABASE_SSL_ROOT_CERT", None),
    ("DATABASE_SSL_ROOT_CERT", "missing-cert-file"),
    ("APP_TRUSTED_HOSTS", None),
    ("APP_TRUSTED_HOSTS", ".example.com"),
], ids=[
    "missing-secret", "short-secret", "missing-database", "sqlite-target", "incomplete-postgres",
    "tls-query-override", "transaction-pooler", "missing-ca-setting", "missing-ca-file",
    "missing-hosts", "wildcard-host",
])
def test_production_startup_rejects_missing_or_invalid_settings(production_environment, monkeypatch, variable, value):
    if value is None:
        monkeypatch.delenv(variable)
    else:
        monkeypatch.setenv(variable, value)
    with pytest.raises(RuntimeError, match=variable) as error:
        create_app(production=True)
    assert "canary" not in str(error.value)


def test_wsgi_keeps_debug_off_and_uses_verified_postgres_without_dotenv(production_environment, monkeypatch):
    def unexpected_dotenv():
        pytest.fail("The production factory attempted to read dotenv")

    monkeypatch.setattr("app.load_dotenv", unexpected_dotenv)
    monkeypatch.setenv("FLASK_DEBUG", "1")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    application = runpy.run_path("wsgi.py")["app"]
    assert application.config["DEBUG"] is False
    assert application.config["TESTING"] is False
    assert application.config["SESSION_COOKIE_SECURE"] is True
    assert application.config["SESSION_COOKIE_HTTPONLY"] is True
    assert application.config["SESSION_COOKIE_SAMESITE"] == "Lax"

    with application.app_context():
        assert db.engine.dialect.name == "postgresql"
        assert db.engine.url.database == "example"
        assert db.engine.hide_parameters
        assert db.engine.pool.size() == 2
        connect = application.config["SQLALCHEMY_ENGINE_OPTIONS"]["connect_args"]
        assert connect["sslmode"] == "verify-full"
        assert connect["gssencmode"] == "disable"
        assert connect["sslrootcert"] == str(production_environment)
        assert connect["connect_timeout"] == 5


def test_production_trusts_configured_ingress_and_rejects_other_hosts(production_environment, monkeypatch):
    monkeypatch.delenv("APP_TRUSTED_HOSTS")
    monkeypatch.setenv("RENDER_EXTERNAL_HOSTNAME", "budget.example.com")
    application = create_app(production=True)
    application.add_url_rule("/scheme-for-test", view_func=lambda: request.scheme)
    client = application.test_client()
    headers = {"X-Forwarded-Host": "untrusted.example", "X-Forwarded-Proto": "http"}
    response = client.get("/scheme-for-test", base_url="http://budget.example.com", headers=headers)
    assert response.get_data(as_text=True) == "https"
    assert client.get("/api/health", base_url="https://untrusted.example").status_code == 400


def test_production_database_health_failure_is_sanitized(production_environment, monkeypatch):
    def unavailable(*args, **kwargs):
        raise OperationalError("private-query", {}, ValueError("private-details"))

    monkeypatch.setattr(db.session, "execute", unavailable)
    result = create_app(production=True).test_client().get(
        "/api/health/database", base_url="https://budget.example.com"
    )
    assert result.status_code == 503
    assert result.json == {"status": "unavailable", "database": "disconnected"}
