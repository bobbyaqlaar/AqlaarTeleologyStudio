"""Postgres URLs for API tests that create a database.

Unset ``OTS_TEST_ADMIN_URL`` keeps the local compose server. A set
``OTS_DATABASE_URL`` is not that server: tests must not create databases on
whatever database the shell happens to name.
"""

from __future__ import annotations

import os
from urllib.parse import urlparse

from credentials import required
from endpoints import endpoint


def _local_admin() -> str:
    """The local compose server's maintenance database, composed not carried.

    PB-119: the credential comes from the environment, the host and port from
    ``apps/web/config/endpoints.json``.
    """
    host = endpoint("services.postgres.host")
    port = endpoint("services.postgres.port")
    user = required("OTS_DB_USER")
    password = required("OTS_DB_PASSWORD")
    return f"postgresql://{user}:{password}@{host}:{port}/postgres"


def admin_url() -> str:
    """Maintenance-database URL. CI sets ``OTS_TEST_ADMIN_URL``."""
    raw = (os.getenv("OTS_TEST_ADMIN_URL") or "").strip() or _local_admin()
    prefix = "postgresql+psycopg://"
    if raw.startswith(prefix):
        raw = "postgresql://" + raw[len(prefix) :]
    return raw


def app_url(db_name: str) -> str:
    """SQLAlchemy URL for a database created through :func:`admin_url`."""
    parsed = urlparse(admin_url())
    if parsed.scheme not in {"postgresql", "postgres"} or not parsed.netloc:
        raise ValueError("OTS_TEST_ADMIN_URL must be a postgresql URL with a host")
    if not db_name or "/" in db_name:
        raise ValueError("database name must be a single path segment")
    return f"postgresql+psycopg://{parsed.netloc}/{db_name}"
