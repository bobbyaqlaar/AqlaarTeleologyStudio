"""/health is ok only when Postgres and Fuseki both answered."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from fastapi import Response

API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))


def test_both_up_is_ok() -> None:
    from main import health_verdict

    assert health_verdict(True, "ok") == ("ok", 200)


def test_postgres_down_is_not_ok() -> None:
    from main import health_verdict

    status, code = health_verdict(True, "down")
    assert status == "down"
    assert code == 503
    assert status != "ok"


def test_postgres_not_measured_is_not_ok() -> None:
    from main import health_verdict

    status, code = health_verdict(True, "not_measured")
    assert status == "not_measured"
    assert code == 503


def test_an_unknown_postgres_value_is_not_measured() -> None:
    from main import health_verdict

    status, code = health_verdict(True, "")
    assert status == "not_measured"
    assert code == 503


def test_fuseki_down_with_postgres_up_is_degraded() -> None:
    from main import health_verdict

    status, code = health_verdict(False, "ok")
    assert status == "degraded"
    assert code == 200
    assert status != "ok"


def test_select_failure_is_down(monkeypatch) -> None:
    import db

    def refuse() -> None:
        raise OSError("connection refused")

    monkeypatch.setattr(db.engine, "connect", refuse)
    assert db.postgres_state() == "down"


def test_route_fails_when_postgres_is_down(monkeypatch) -> None:
    import main

    async def ping() -> bool:
        return True

    monkeypatch.setattr(main.fuseki, "ping", ping)
    monkeypatch.setattr(main, "postgres_state", lambda: "down")
    response = Response()
    body = asyncio.run(main.health(response))
    assert response.status_code == 503
    assert body.status == "down"
    assert body.postgres == "down"
    assert body.fuseki is True
