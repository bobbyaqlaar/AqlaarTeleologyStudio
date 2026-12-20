"""The suite runs on an empty database, as CI's is.

PB-137. On GitHub's first run of this suite, nine DB-backed tests failed with
`relation "audit_events" does not exist`: they ran before any test had created
the schema, which on a developer's long-lived database already existed. This
test reproduces that condition — a new, empty database on the same server —
and runs one of those modules against it.

Needs Postgres, like the rest of the suite. Creates and drops only its own
`ots_fresh_<hex>` database.
"""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from credentials import database_url

TESTS = Path(__file__).resolve().parent
# Six of the nine CI failures. It needs the schema and does not create it.
MODULE = TESTS / "test_gap_reply_bounded.py"


def test_a_db_module_passes_on_an_empty_database() -> None:
    assert MODULE.is_file(), MODULE
    server = make_url(database_url())
    name = f"ots_fresh_{uuid.uuid4().hex[:12]}"
    admin = create_engine(server, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{name}"'))
    try:
        env = dict(os.environ)
        env["OTS_DATABASE_URL"] = server.set(database=name).render_as_string(
            hide_password=False
        )
        run = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                str(MODULE),
                "-q",
                "-p",
                "no:cacheprovider",
            ],
            cwd=TESTS.parents[2],
            env=env,
            capture_output=True,
            text=True,
            timeout=600,
        )
        tail = "\n".join(run.stdout.splitlines()[-15:])
        assert run.returncode == 0, f"{MODULE.name} on an empty database:\n{tail}"
        assert " passed" in tail, f"no test ran:\n{tail}"
    finally:
        with admin.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


def test_only_an_unreachable_server_is_tolerated() -> None:
    import pytest
    from sqlalchemy.exc import OperationalError

    from conftest import build_schema

    def _url() -> str:
        return "postgresql+psycopg://h/db"

    def _refused() -> None:
        raise OperationalError("SELECT 1", {}, ConnectionRefusedError("refused"))

    with pytest.warns(UserWarning, match="schema not created: Postgres unreachable"):
        build_schema(_url, _refused)

    def _broken_migration() -> None:
        raise RuntimeError("revision abc123 failed")

    with pytest.raises(RuntimeError, match="revision abc123"):
        build_schema(_url, _broken_migration)


def test_missing_credentials_leave_the_unit_tests_running() -> None:
    """With no .env, the fixture names the variable and does not stop the suite."""
    import pytest

    from conftest import build_schema

    def _unset() -> str:
        raise RuntimeError("OTS_DB_USER is not set.")

    def _never() -> None:
        raise AssertionError("init ran without a database URL")

    with pytest.warns(UserWarning, match="schema not created: OTS_DB_USER is not set"):
        build_schema(_unset, _never)
