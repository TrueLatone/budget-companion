"""Production entry point for the WSGI server and Flask administration CLI."""

from app import create_app

app = create_app(production=True)
