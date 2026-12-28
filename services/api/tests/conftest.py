"""Put the API package on sys.path before test modules import it.

The app modules are imported as `auth`, `db`, and the routers. That is the
layout `uvicorn --app-dir services/api` uses. The insert lives here so those
imports can sit at the top of each test module.
"""

from __future__ import annotations

import os
import re
import sys
import warnings
from collections.abc import Callable, Iterator
from pathlib import Path

import httpx
import pytest
from dotenv import load_dotenv

_TESTS_DIR = Path(__file__).resolve().parent
_API_DIR = _TESTS_DIR.parent
# API first, then this directory, so `postgres_url` resolves here and `auth`
# still resolves in the API directory. This directory has no module that
# shares a name with an API module.
if str(_API_DIR) not in sys.path:
    sys.path.insert(0, str(_API_DIR))
if str(_TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(_TESTS_DIR))

# Credentials come from the environment (PB-119), so the suite loads the same
# gitignored .env the app loads in `main.py`. `load_dotenv` does not override an
# existing variable, so CI's step `env:` still wins.
load_dotenv(_API_DIR.parents[1] / ".env")

# PB-124. The suite talks to a LOCAL model or to nothing: `generate_json` under
# this provider has no fallback, so a module that forgets to monkeypatch it
# cannot reach OpenRouter or Anthropic — and the .env just loaded holds working
# keys for both, which is how a test run came to be billed.
# Assigned, not setdefault: a stray OTS_LLM_PROVIDER in that .env must not be
# able to put the suite back on a hosted model.
os.environ["OTS_LLM_PROVIDER"] = "ollama"

# PB-155. Graphs are stored, so the suite writes to a dataset of its own and
# removes it afterwards. Assigned, not setdefault: a dataset named in .env is
# somebody's data. The process id lets two runs go side by side.
DATASET_RUN = re.compile(r"ots-test-(\d+)")
os.environ["FUSEKI_DATASET"] = f"ots-test-{os.getpid()}"

# PB-163. The same for Postgres, and assigned for the same reason. Set before a
# test module imports `db`, which reads it once.
_DATABASE = f"ots_test_{os.getpid()}"


def _own_database_url() -> str:
    from postgres_url import app_url

    try:
        return app_url(_DATABASE)
    except RuntimeError:
        # No credential. Blank, not left alone: the shell's value may name a real
        # database, and a blank one fails on the missing credential by name.
        return ""


os.environ["OTS_DATABASE_URL"] = _own_database_url()


def _is_running(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def finished_runs(names: list[str], pattern: re.Pattern[str]) -> list[str]:
    """This run's own store, and those of runs that ended without removing theirs.

    `pattern` captures the process id. Fuseki lists its names with a slash.
    """
    found = [m for name in names if (m := pattern.fullmatch(name.removeprefix("/")))]
    return [
        match[0]
        for match in found
        if int(match[1]) == os.getpid() or not _is_running(int(match[1]))
    ]


@pytest.fixture(scope="session", autouse=True)
def _own_dataset() -> Iterator[None]:
    yield
    try:
        import fuseki_client as fc

        with httpx.Client(
            auth=(fc.FUSEKI_USER, fc.FUSEKI_PASSWORD), timeout=60
        ) as client:
            admin = f"{fc.FUSEKI_URL}/$/datasets"
            listed = client.get(admin).raise_for_status().json()["datasets"]
            names = [item["ds.name"] for item in listed]
            for name in finished_runs(names, DATASET_RUN):
                client.delete(f"{admin}/{name}").raise_for_status()
    except (RuntimeError, httpx.HTTPError) as exc:
        # No credentials or no Fuseki: the next run removes what this one left.
        warnings.warn(f"test datasets not removed: {type(exc).__name__}", stacklevel=1)


# PB-137. The schema the app builds at startup (`main.lifespan` → `init_db`),
# built once before the first test, so no DB-backed test depends on an earlier
# module having called `init_db()`. On CI's empty database nine tests failed
# with `relation "audit_events" does not exist` for exactly that reason.
def build_schema(resolve_url, init) -> None:
    """Resolve the database URL, then run `init`; tolerate only a missing
    credential or an unreachable Postgres, and say which."""
    from sqlalchemy.exc import OperationalError

    try:
        resolve_url()
    except RuntimeError as exc:
        # No .env: the unit tests still run, as they did before this fixture;
        # every DB-backed test still fails on the same error. The message names
        # the variable, never a value (credentials.required).
        warnings.warn(f"schema not created: {exc}", stacklevel=1)
        return
    try:
        init()
    except OperationalError as exc:
        # The unit tests still run, and every DB-backed test still fails on its
        # own connection error, as on any cold machine. Anything else — a broken
        # migration — is a defect, and is raised.
        warnings.warn(
            f"schema not created: Postgres unreachable ({type(exc.orig).__name__})",
            stacklevel=1,
        )


def _init_db() -> None:
    import own_database
    from db import init_db

    own_database.recreate(_DATABASE)
    init_db()


@pytest.fixture(scope="session", autouse=True)
def _schema_before_the_suite() -> Iterator[None]:
    from sqlalchemy.exc import SQLAlchemyError

    import own_database
    from credentials import database_url

    build_schema(database_url, _init_db)
    yield
    try:
        for name in finished_runs(own_database.names(), own_database.API_RUN):
            own_database.drop(name)
    except (RuntimeError, SQLAlchemyError) as exc:
        # No credentials or no Postgres: the next run removes what this one left.
        warnings.warn(f"test databases not removed: {type(exc).__name__}", stacklevel=1)


# PB-129. The live-model test is opt-in, and "1 skipped" in a green summary is
# easy to read as nothing to see. So say, by name, which of the three it was.
_LIVE_MODULE = "test_llm_live_ollama.py"


def live_ollama_verdict(outcomes: list[str]) -> str | None:
    """The summary line, or None when this run did not collect the live test."""
    if not outcomes:
        return None
    if "failed" in outcomes or "error" in outcomes:
        return "LIVE OLLAMA TEST: FAILED"
    if "passed" in outcomes:
        return "LIVE OLLAMA TEST: passed against the real daemon"
    return (
        "LIVE OLLAMA TEST: NOT RUN — this result says nothing about the real "
        "ollama path. Set OTS_LIVE_OLLAMA=1 to run it."
    )


def pytest_terminal_summary(terminalreporter: pytest.TerminalReporter) -> None:
    verdict = live_ollama_verdict(
        [
            outcome
            for outcome in ("passed", "failed", "error", "skipped")
            for report in terminalreporter.stats.get(outcome, [])
            if _LIVE_MODULE in report.nodeid
        ]
    )
    if verdict:
        terminalreporter.write_line(verdict)


@pytest.fixture
def join() -> Iterator[Callable[..., None]]:
    """Put a stakeholder on an engagement: they sign in, a consultant adds them.

    `people` rows this makes are removed, because these modules share the
    developer's database, where a consultant would find them in the picker.
    """
    from db import get_session
    from db_models import PersonRow

    made: list[str] = []

    def _join(client, engagement_id: str, headers: dict[str, str], units=()) -> None:
        user_id = headers["X-OTS-User-Id"]
        with get_session() as session:
            if session.get(PersonRow, user_id) is None:
                made.append(user_id)
        client.get("/api/v1/engagements", headers=headers).raise_for_status()
        added = client.post(
            f"/api/v1/engagements/{engagement_id}/participants",
            json={
                "userId": user_id,
                "displayName": "Sam",
                "role": "stakeholder",
                "functionUnits": list(units),
            },
        )
        assert added.status_code == 200, added.text

    yield _join
    with get_session() as session:
        for user_id in made:
            session.delete(session.get(PersonRow, user_id))
        session.commit()
