import os

import pytest
from app import create_app
from app.extensions import db

# Collection and app factories in this suite must never pick up a live DSN.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["PYTHON_DOTENV_DISABLED"] = "1"


@pytest.fixture()
def app():
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "unit-test-only",
        "SQLALCHEMY_DATABASE_URI": "sqlite://",
        "WTF_CSRF_ENABLED": False,
    })
    with app.app_context():
        db.create_all()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()
