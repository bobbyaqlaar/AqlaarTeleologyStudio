"""Credentials come from the environment, never from code or a config file.

PB-119. Every reader here raises when a value is unset or blank, naming the
variable and pointing at ``.env.example``. There is no default: a baked-in
password is what this module exists to remove, and a blank one handed to a
driver is worse than an error.

``.env`` is gitignored and loaded by ``main.py`` for the app and by the test
``conftest.py`` for the suite. Endpoints are not credentials and live in
``apps/web/config/endpoints.json`` (PB-118); only the user and password come
from here.
"""

from __future__ import annotations

import os

from endpoints import endpoint, endpoint_from_env_or

TEMPLATE = ".env.example"


def required(env_name: str) -> str:
    """The environment variable's value. Raises if it is unset or blank."""
    value = os.getenv(env_name)
    if value is None or not value.strip():
        raise RuntimeError(
            f"{env_name} is not set. Credentials come from the environment, not from "
            f"source: add it to the gitignored .env, which {TEMPLATE} documents."
        )
    return value


def database_url() -> str:
    """``OTS_DATABASE_URL`` when set, else composed from the configured host.

    The one ladder, in one place: the variable CI and compose already set, then
    the endpoint from ``apps/web/config/endpoints.json`` with the credentials
    from the environment, then an error. Never a literal. ``OTS_DB_NAME`` changes
    the database alone, so naming one never needs a credential (PB-163).
    """
    from_env = os.getenv("OTS_DATABASE_URL")
    if from_env is not None and from_env.strip():
        return from_env
    host = endpoint("services.postgres.host")
    port = endpoint("services.postgres.port")
    database = endpoint_from_env_or("OTS_DB_NAME", "services.postgres.database")
    user = required("OTS_DB_USER")
    password = required("OTS_DB_PASSWORD")
    return f"postgresql+psycopg://{user}:{password}@{host}:{port}/{database}"
