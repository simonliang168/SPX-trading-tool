"""WSGI entrypoint for hosted Flask."""

from iching_risk.server import create_app

app = create_app()
