"""Put the API package on sys.path before test modules import it.

The app modules are imported as `auth`, `db`, and the routers. That is the
layout `uvicorn --app-dir services/api` uses. The insert lives here so those
imports can sit at the top of each test module.
"""

from __future__ import annotations

import os
import sys
import warnings
from pathlib import Path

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
    from db import init_db

    init_db()


@pytest.fixture(scope="session", autouse=True)
def _schema_before_the_suite() -> None:
    from credentials import database_url

    build_schema(database_url, _init_db)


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
