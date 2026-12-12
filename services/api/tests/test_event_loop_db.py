"""PB-132 — no `async def` in this API may make a database call on the event loop.

A synchronous DB call inside an ``async def`` stops every request on the
worker until it returns. Measured live on ``385856c``, with a table lock held
for 5s: the event-loop probe stalled **4.13s** while ``GET /process-model``
read the locked table inline, and **0.04s** while ``GET …/progress`` read its
locked table through ``asyncio.to_thread``.

Two guards:

- **Static.** An AST scan of every module in ``services/api``. A sync
  function "reaches the DB" when it calls ``get_session``/``Session`` or
  another such function, transitively and across modules. An ``async def``
  offends when it calls one outside a nested function: a nested function is
  what gets handed to ``asyncio.to_thread``. Only ``main.lifespan`` is exempt,
  and the exemption is asserted to still be needed.
- **Behavioural.** ``get_session`` is slowed by 0.5s, and a ticker measures
  the longest stretch the loop could not run while a route works. One route
  from each shape is checked: one whose session used to be held across an
  ``await`` (``get_process_model``), and one with a self-contained DB block
  (``gaps_router.analyze``).
"""

from __future__ import annotations

import ast
import asyncio
import time
from pathlib import Path

import pytest
from sqlmodel import Session

from tests.test_llm_event_loop import MAX_STALL_S, SLOW_CALL_S, _stall_during

API_DIR = Path(__file__).resolve().parents[1]
DB_ENTRY_POINTS = {"get_session", "Session"}

# main.lifespan runs init_db() before the server accepts its first request, so
# there is no other request for it to hold up.
EXEMPT = {("main.py", "lifespan")}

# 54 measured on 385856c. A scan that resolves far fewer is broken, not clean.
MIN_DB_REACHING_FUNCTIONS = 40


def _calls_outside_nested(fn: ast.AST) -> list[str]:
    """Names called in ``fn``'s own body, not inside a function nested in it."""
    names: list[str] = []

    def visit(node: ast.AST) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                continue
            if isinstance(child, ast.Call):
                func = child.func
                if isinstance(func, ast.Name):
                    names.append(func.id)
                elif isinstance(func, ast.Attribute):
                    names.append(func.attr)
            visit(child)

    visit(fn)
    return names


def _scan() -> tuple[set[tuple[str, str]], set[str]]:
    """(offending async functions as (file, name), DB-reaching sync names)."""
    trees = {p.name: ast.parse(p.read_text()) for p in sorted(API_DIR.glob("*.py"))}
    sync_defs: dict[str, list[ast.FunctionDef]] = {}
    async_defs: list[tuple[str, ast.AsyncFunctionDef]] = []
    for name, tree in trees.items():
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                sync_defs.setdefault(node.name, []).append(node)
            elif isinstance(node, ast.AsyncFunctionDef):
                async_defs.append((name, node))

    reaching = set(DB_ENTRY_POINTS)
    grew = True
    while grew:
        grew = False
        for fname, defs in sync_defs.items():
            if fname in reaching:
                continue
            if any(set(_calls_outside_nested(d)) & reaching for d in defs):
                reaching.add(fname)
                grew = True

    offending = {
        (file, fn.name)
        for file, fn in async_defs
        if set(_calls_outside_nested(fn)) & reaching
    }
    return offending, reaching - DB_ENTRY_POINTS


def test_no_async_function_touches_the_database_on_the_loop() -> None:
    offending, _ = _scan()
    assert offending - EXEMPT == set(), (
        "these async functions make a DB call on the event loop; move it into a "
        "nested function run with asyncio.to_thread (PB-132): "
        f"{sorted(offending - EXEMPT)}"
    )


def test_no_async_function_is_handed_a_session() -> None:
    """The scan above keys on how a session is OPENED. An ``async def`` given
    an open session would query it on the loop without opening anything, which
    is exactly what ``_build_response(session, …)`` did before PB-132."""
    taking = sorted(
        f"{path.name}:{node.name}"
        for path in sorted(API_DIR.glob("*.py"))
        for node in ast.walk(ast.parse(path.read_text()))
        if isinstance(node, ast.AsyncFunctionDef)
        and any(a.arg == "session" for a in node.args.args + node.args.kwonlyargs)
    )
    assert taking == [], f"async functions that take a session: {taking}"


def test_the_exemption_is_still_needed_and_the_scan_sees_the_database() -> None:
    offending, reaching = _scan()
    assert EXEMPT <= offending, (
        "main.lifespan no longer reaches the DB: remove the stale exemption"
    )
    assert len(reaching) >= MIN_DB_REACHING_FUNCTIONS, (
        f"the scan resolved only {len(reaching)} DB-reaching functions; it is "
        "broken, so its empty result above proves nothing"
    )


# --- behavioural -----------------------------------------------------------

STREAM = "custom-loop-check"


class _SlowSession(Session):
    """A real session whose opening takes SLOW_CALL_S, like a stalled database."""

    def __enter__(self) -> "_SlowSession":
        time.sleep(SLOW_CALL_S)
        return super().__enter__()


def _slow_get_session() -> Session:
    from db import engine

    return _SlowSession(engine)


def _engagement_with_custom_stream() -> str:
    from fastapi.testclient import TestClient

    from main import app

    client = TestClient(app)
    headers = {"X-OTS-Role": "consultant"}
    created = client.post(
        "/api/v1/engagements",
        json={"name": "PB-132", "client": "Zeta", "industry": "generic"},
        headers=headers,
    )
    assert created.status_code == 200, created.text
    eng = created.json()
    cfg = client.patch(
        f"/api/v1/engagements/{eng['id']}/config",
        json={
            "industry": "generic",
            "enterpriseFunctions": eng["enterpriseFunctions"],
            "valueStreams": [
                {
                    "type": STREAM,
                    "label": "Loop Check",
                    "enabled": True,
                    "origin": "custom",
                    "sourceIndustry": None,
                }
            ],
            "autoLoadTemplates": True,
        },
        headers=headers,
    )
    assert cfg.status_code == 200, cfg.text
    state = client.get(f"/api/v1/process/{eng['id']}/{STREAM}", headers=headers)
    assert state.status_code == 200, state.text
    return eng["id"]


def _actor():
    from audit import Actor

    return Actor(id="user-consultant", name="C", role="consultant", function_units=[])


def test_the_process_model_read_does_not_stall_the_loop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Its session used to stay open across ``await fuseki.ancestor_map``."""
    import process_model_router

    eng_id = _engagement_with_custom_stream()
    monkeypatch.setattr(process_model_router, "get_session", _slow_get_session)

    response, stall, elapsed = asyncio.run(
        _stall_during(process_model_router.get_process_model(eng_id, STREAM, _actor()))
    )

    assert response.steps == [], "the route did not answer for the new stream"
    assert elapsed >= SLOW_CALL_S * 0.9, (
        f"the route took {elapsed:.2f}s, so the slowed session was never opened"
    )
    assert stall < MAX_STALL_S, (
        f"the event loop was held {stall:.2f}s of {elapsed:.2f}s by a DB read"
    )


def test_gap_analysis_does_not_stall_the_loop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import gaps_router

    async def _answer(*_args: object, **_kwargs: object) -> tuple[dict, str]:
        return {"suggestions": []}, "ollama"

    eng_id = _engagement_with_custom_stream()
    monkeypatch.setattr(gaps_router, "generate_json", _answer)
    monkeypatch.setattr(gaps_router, "get_session", _slow_get_session)

    response, stall, elapsed = asyncio.run(
        _stall_during(gaps_router.analyze(eng_id, STREAM, _actor()))
    )

    assert response.source == "heuristic+ollama"
    assert elapsed >= SLOW_CALL_S * 0.9, (
        f"the route took {elapsed:.2f}s, so the slowed session was never opened"
    )
    assert stall < MAX_STALL_S, (
        f"the event loop was held {stall:.2f}s of {elapsed:.2f}s by a DB read"
    )
