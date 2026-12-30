"""PB-172: why a model failed goes to the log, never to a screen or the audit trail.

The providers fail here with text nobody could mistake, and the whole answer is
searched for it. Both hosted providers are replaced, so nothing is called.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import select

import agents_router
import llm
from agent_schedule import upsert_schedule_row
from db import get_session
from db_models import AuditEventRow
from main import app

HEADERS = {"X-OTS-Role": "consultant"}
SENTENCE = (
    "The AI model is unavailable, so nothing was drafted. "
    "Try again later, or carry on by hand."
)
#: Every route that asks a model and has nothing to offer without one.
ROUTES = [
    "draft-teleology",
    "bridge-gaps",
    "draft-process-tags",
    "draft-ontology-links",
    "draft-bpmn-edits",
]


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def eng(client: TestClient) -> str:
    """Order to Cash loaded, opened, and with a goal to bridge towards."""

    def ok(reply: httpx.Response) -> dict:
        assert reply.status_code == 200, reply.text
        return reply.json()

    def get(path: str) -> dict:
        return ok(client.get(f"/api/v1/{path}", headers=HEADERS))

    created = client.post(
        "/api/v1/engagements",
        json={"name": "PB-172", "client": "Zeta", "industry": "generic"},
        headers=HEADERS,
    )
    eng = ok(created)["id"]
    base = f"/api/v1/engagements/{eng}/streams/o2c/load-baseline"
    ok(client.post(base, headers=HEADERS))
    get(f"process/{eng}/o2c")
    get(f"ontology/{eng}/o2c")
    rows = get(f"teleology/{eng}")["rows"]
    row_id = next(row["id"] for row in rows if row["streamType"] == "o2c")
    ok(
        client.patch(
            f"/api/v1/teleology/{eng}/rows/{row_id}",
            json={"goals": ["Ship in a day"]},
            headers=HEADERS,
        )
    )
    return eng


@pytest.fixture
def broken(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """Both hosted providers refuse, each with its own text and a key in use."""
    marks = {name: f"{name}-{uuid.uuid4().hex}" for name in ("first", "second", "key")}

    def refuse(request: httpx.Request) -> httpx.Response:
        assert marks["key"] in request.headers["Authorization"]
        raise httpx.ConnectError(f"see https://billing.example/{marks['first']}")

    client_class = httpx.AsyncClient
    monkeypatch.setattr(
        llm.httpx,
        "AsyncClient",
        lambda **kwargs: client_class(transport=httpx.MockTransport(refuse), **kwargs),
    )

    async def _claude(*args: object) -> dict:
        raise RuntimeError(f"credit too low, request {marks['second']}")

    monkeypatch.setattr(llm, "_claude_json", _claude)
    monkeypatch.setenv("OPENROUTER_API_KEY", marks["key"])
    monkeypatch.setenv("OTS_LLM_PROVIDER", "hosted")
    return marks


@pytest.fixture
def graph(monkeypatch: pytest.MonkeyPatch) -> None:
    """One concept: ``broken`` also cuts the way to Fuseki."""

    async def _classes(graph_uri: str) -> list[dict]:
        return [{"uri": "urn:c", "label": "Order", "linkedBpmnElements": []}]

    async def _no_hits(*args: object, **kwargs: object) -> list[dict]:
        return []

    monkeypatch.setattr(agents_router.fuseki, "fetch_graph", _classes)
    monkeypatch.setattr(agents_router.fuseki, "search_thesaurus", _no_hits)


def _logged(caplog: pytest.LogCaptureFixture) -> str:
    return "\n".join(record.getMessage() for record in caplog.records)


def test_every_route_that_needs_a_model_is_tried_here() -> None:
    drafting = {
        route.path.rsplit("/", 1)[-1]
        for route in agents_router.router.routes
        if "/draft-" in route.path or "/bridge-" in route.path
    }
    # This one falls back to alignment scores, and answers 200.
    assert drafting == {*ROUTES, "draft-initiatives"}


@pytest.mark.parametrize("route", ROUTES)
def test_the_screen_gets_one_sentence_and_the_log_gets_both_causes(
    client, eng, broken, graph, caplog, route: str
) -> None:
    caplog.set_level(logging.WARNING)
    reply = client.post(f"/api/v1/agents/{eng}/o2c/{route}", headers=HEADERS)
    assert reply.status_code == 502, reply.text
    assert reply.json() == {"detail": SENTENCE}
    logged = _logged(caplog)
    assert broken["first"] in logged
    assert broken["second"] in logged
    assert broken["key"] not in logged


def test_a_draft_that_goes_on_without_the_model_does_not_say_why_either(
    client, eng, broken, graph, caplog
) -> None:
    caplog.set_level(logging.WARNING)
    for path in (f"gaps/{eng}/o2c/analyze", f"agents/{eng}/draft-initiatives"):
        caplog.clear()
        reply = client.post(f"/api/v1/{path}", headers=HEADERS)
        assert reply.status_code == 200, reply.text
        assert reply.json()["source"] == "heuristic"
        assert not [mark for mark in broken.values() if mark in reply.text]
        logged = _logged(caplog)
        assert broken["first"] in logged
        assert broken["second"] in logged


def test_the_exception_names_both_causes(broken) -> None:
    """The command-line import has no other place to read them."""
    with pytest.raises(llm.LlmUnavailable) as raised:
        asyncio.run(llm.generate_json("s", "u", {"type": "object"}))
    assert broken["first"] in str(raised.value)
    assert broken["second"] in str(raised.value)


def test_a_second_provider_that_answers_does_not_hide_the_first_one_s_failure(
    client, eng, broken, graph, caplog, monkeypatch
) -> None:
    async def _claude(*args: object) -> dict:
        return {"suggestions": []}

    monkeypatch.setattr(llm, "_claude_json", _claude)
    caplog.set_level(logging.WARNING)
    reply = client.post(f"/api/v1/agents/{eng}/o2c/draft-process-tags", headers=HEADERS)
    assert reply.status_code == 200, reply.text
    assert reply.json()["source"] == "claude"
    assert broken["first"] not in reply.text
    assert broken["first"] in _logged(caplog)


@pytest.mark.parametrize("provider", ["ollama", "stub"])
def test_a_local_model_s_address_stays_in_the_log_too(
    client, eng, graph, caplog, monkeypatch, provider: str
) -> None:
    mark = uuid.uuid4().hex

    async def _down(*args: object) -> dict:
        raise OSError(f"no route to {mark}")

    monkeypatch.setattr(llm, f"_{provider}_json", _down)
    monkeypatch.setenv("OTS_LLM_PROVIDER", provider)
    monkeypatch.setenv("ENVIRONMENT", "testing")
    caplog.set_level(logging.WARNING)
    reply = client.post(f"/api/v1/agents/{eng}/o2c/draft-process-tags", headers=HEADERS)
    assert (reply.status_code, reply.json()) == (502, {"detail": SENTENCE})
    assert mark in _logged(caplog)


@pytest.mark.parametrize("job", ["process-tags", "ontology-links"])
def test_a_scheduled_run_records_the_sentence(
    client, eng, broken, graph, caplog, monkeypatch, job: str
) -> None:
    now = datetime.now(timezone.utc)
    with get_session() as session:
        row = upsert_schedule_row(
            None,
            engagement_id=eng,
            stream_type="o2c",
            job_type=job,
            enabled=True,
            interval_hours=24,
            now=now - timedelta(hours=1),
        )
        session.add(row)
        session.commit()
        schedule_id = row.id

    due = agents_router.select_due_schedules
    monkeypatch.setattr(
        agents_router,
        "select_due_schedules",
        lambda session, *, now, limit=20: [
            r for r in due(session, now=now, limit=1000) if r.id == schedule_id
        ],
    )
    monkeypatch.setenv("OTS_CRON_SECRET", "good")
    caplog.set_level(logging.WARNING)
    reply = client.post("/api/v1/agents/run-due", headers={"X-OTS-Cron-Secret": "good"})
    assert reply.status_code == 200, reply.text
    (result,) = reply.json()["results"]
    assert (result["status"], result["detail"]) == ("failed", SENTENCE)
    with get_session() as session:
        (event,) = session.exec(
            select(AuditEventRow).where(AuditEventRow.artefact_id == schedule_id)
        ).all()
    assert event.detail["detail"] == SENTENCE
    assert not [mark for mark in broken.values() if mark in str(event.detail)]
    assert broken["second"] in _logged(caplog)
