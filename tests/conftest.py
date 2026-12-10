import os
import pytest
from app import create_app
from app.config import normalize_database_url
from app.extensions import db


@pytest.fixture()
def app():
    db_uri = normalize_database_url(os.getenv("TEST_DATABASE_URL", "sqlite://"))
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "unit-test-only",
        "SQLALCHEMY_DATABASE_URI": db_uri,
        "WTF_CSRF_ENABLED": False,
    })
    with app.app_context():
        if db_uri.startswith("postgresql"):
            db.drop_all()
        db.create_all()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture()
def client(app):
    return app.test_client()
