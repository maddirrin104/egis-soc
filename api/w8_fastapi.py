"""Thin FastAPI host for the existing, synthetic-only W8 WSGI API.

This adapter deliberately does not accept actual archives or a source path.
The existing W8 application remains the owner of incident scope, reporting,
evidence lookup, and authenticated local review semantics.
"""

from __future__ import annotations

from pathlib import Path

from a2wsgi import WSGIMiddleware
from fastapi import FastAPI

from egis_soc.w8_api import create_app
from egis_soc.w8_auth import ReviewSessions


ROOT = Path(__file__).resolve().parents[1]


def build_app(*, sessions: ReviewSessions | None = None,
              review_directory: Path | None = None) -> FastAPI:
    """Mount the tested W8 contract without duplicating pipeline logic."""
    if (sessions is None) != (review_directory is None):
        raise ValueError("review_sessions_and_directory_required_together")
    app = FastAPI(title="EGIS-SOC synthetic analyst demo", docs_url=None,
                  redoc_url=None, openapi_url=None)
    app.mount("/", WSGIMiddleware(create_app(
        ROOT, sessions=sessions, review_directory=review_directory)))
    return app


app = build_app()
