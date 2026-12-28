"""The databases the test suites make for themselves, and the only way to drop one.

PB-163. The suites wrote to the developer's `ots` database and left thousands of
engagements in it. The API suite now has `ots_test_<pid>` and the browser suite
`profiles.e2e.database`. Both functions refuse any other name.

Playwright runs this file: `python own_database.py recreate|drop` acts on the
browser suite's database.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

if __name__ == "__main__":
    # Under pytest, conftest.py has done both.
    from dotenv import load_dotenv

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    load_dotenv(Path(__file__).resolve().parents[3] / ".env")

from endpoints import endpoint
from postgres_url import app_url

API_RUN = re.compile(r"ots_test_(\d+)")


def checked(name: str) -> str:
    """The name, when it is one of the suites' own. Raises for any other."""
    if API_RUN.fullmatch(name) or name == endpoint("profiles.e2e.database"):
        if name != endpoint("services.postgres.database"):
            return name
    raise ValueError(f"{name!r} is not a test database")


def _run(*statements: str) -> list[str]:
    engine = create_engine(app_url("postgres"), isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            for statement in statements:
                connection.execute(text(statement))
            return list(
                connection.execute(text("SELECT datname FROM pg_database")).scalars()
            )
    finally:
        engine.dispose()


def names() -> list[str]:
    """Every database on the server."""
    return _run()


def drop(name: str) -> None:
    # FORCE: the browser suite's API servers are still connected at teardown.
    _run(f'DROP DATABASE IF EXISTS "{checked(name)}" WITH (FORCE)')


def recreate(name: str) -> None:
    drop(name)
    _run(f'CREATE DATABASE "{checked(name)}"')


if __name__ == "__main__":
    {"recreate": recreate, "drop": drop}[sys.argv[1]](endpoint("profiles.e2e.database"))
