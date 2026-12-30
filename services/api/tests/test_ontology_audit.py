"""PB-175: a change to a process's data model is in the audit trail, once.

Whether something changed is read from the graph itself, triple by triple, and
compared with the number of audit rows. The routes are called against a live
Fuseki.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import select

import ontology_router
from db import get_session
from db_models import AuditEventRow
from main import app

HEADERS = {
    "X-OTS-User-Name": "Olga",
    "X-OTS-User-Role": "consultant",
}
STAKEHOLDER = {"X-OTS-User-Id": "audit-sam", "X-OTS-User-Role": "stakeholder"}
STREAM = "o2c"
THESAURUS = "schema/Product"
CONCEPT_URI = f"http://ots.local/thesaurus/{THESAURUS}"
GOAL = "Settle claims in a day"
#: Not Turtle, so Fuseki refuses it.
BROKEN_TTL = Path(__file__)


@dataclass
class Graph:
    """One engagement, driven through the routes and read behind them."""

    client: TestClient
    id: str
    uris: dict[str, str] = field(default_factory=dict)

    def raw(self, verb: str, path: str, headers=HEADERS, **body) -> httpx.Response:
        url = f"/api/v1/ontology/{self.id}/{STREAM}{path}"
        return self.client.request(verb, url, json=body or None, headers=headers)

    def ok(self, verb: str, path: str, **body) -> httpx.Response:
        reply = self.raw(verb, path, **body)
        assert reply.status_code in (200, 204), reply.text
        return reply

    def add(self, name: str) -> str:
        self.uris[name] = self.ok("POST", "/classes", label=name).json()["uri"]
        return self.uris[name]

    def triples(self) -> list[tuple[str, ...]]:
        """Every triple of this process and of the engagement's shared concepts."""
        found = asyncio.run(
            ontology_router.fuseki.query(
                "SELECT ?g ?s ?p ?o WHERE { GRAPH ?g { ?s ?p ?o } "
                f'FILTER(STRSTARTS(STR(?g), "urn:ots:engagement:{self.id}:")) }}'
            )
        )
        return sorted(
            tuple(row[key]["value"] for key in "gspo")
            for row in found["results"]["bindings"]
        )

    def events(self) -> list[AuditEventRow]:
        with get_session() as session:
            rows = session.exec(
                select(AuditEventRow)
                .where(AuditEventRow.engagement_id == self.id)
                .where(AuditEventRow.action.startswith("ontology."))
                .order_by(AuditEventRow.id)
            ).all()
            session.expunge_all()
            return list(rows)

    def step(self) -> dict[str, str]:
        return ontology_router.extract_tasks(
            ontology_router._process_xml(self.id, STREAM)
        )[0]

    def goal(self) -> str:
        base = f"/api/v1/teleology/{self.id}"
        rows = self.client.get(base, headers=HEADERS).json()["rows"]
        row_id = next(row["id"] for row in rows if row["streamType"] == STREAM)
        saved = self.client.patch(
            f"{base}/rows/{row_id}", json={"goals": [GOAL]}, headers=HEADERS
        )
        assert saved.status_code == 200, saved.text
        return row_id


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def graph(client: TestClient) -> Iterator[Graph]:
    created = client.post(
        "/api/v1/engagements",
        json={"name": "PB-175", "client": "Zeta", "industry": "generic"},
        headers=HEADERS,
    )
    assert created.status_code == 200, created.text
    asyncio.run(ontology_router.fuseki.ensure_dataset())
    made = Graph(client, created.json()["id"])
    yield made
    gone = client.delete(f"/api/v1/engagements/{made.id}", headers=HEADERS)
    assert gone.status_code == 204, gone.text


# --- One case for each route that changes the graph ---------------------------


def _load(graph: Graph):
    return {}, {"streamType": STREAM}


def _create(graph: Graph):
    graph.ok("GET", "")
    body = {"label": "Claim", "functionUnit": "finance"}
    return body, {"concept": "Claim", "streamType": STREAM}


def _update(graph: Graph):
    body = {"uri": graph.add("Claim"), "label": "Case", "functionUnit": "sales"}
    change = "name: Claim → Case; function: none → sales"
    said = {"concept": "Case", "change": change, "streamType": STREAM}
    return body, said


def _remove(graph: Graph):
    body = {"uri": graph.add("Claim")}
    return body, {"concept": "Claim", "streamType": STREAM}


def _step(graph: Graph):
    step = graph.step()
    body = {"classUri": graph.add("Claim"), "bpmnElementId": step["id"]}
    return body, {"concept": "Claim", "step": step["name"], "streamType": STREAM}


def _unlink(graph: Graph):
    body, said = _step(graph)
    graph.ok("POST", "/links", **body)
    return body, said


def _thesaurus(graph: Graph):
    body = {"classUri": graph.add("Claim"), "conceptUri": CONCEPT_URI}
    return body, {"concept": "Claim", "thesaurus": THESAURUS, "streamType": STREAM}


def _unmap(graph: Graph):
    body, said = _thesaurus(graph)
    graph.ok("POST", "/concept-mapping", **body)
    return body, said


def _promote(graph: Graph):
    body, said = _thesaurus(graph)
    graph.ok("POST", "/concept-mapping", **body)
    return body, said


def _demote(graph: Graph):
    body, said = _promote(graph)
    graph.ok("POST", "/seeds/promote", **body)
    return body, said


def _goal(graph: Graph):
    body = {"classUri": graph.add("Claim"), "teleologyRowId": graph.goal()}
    return body, {"concept": "Claim", "goal": GOAL, "streamType": STREAM}


def _unlink_goal(graph: Graph):
    body, said = _goal(graph)
    graph.ok("POST", "/goal-links", **body)
    return body, said


CASES = {
    "ontology.loaded": ("POST", "/initialize", _load),
    "ontology.concept_added": ("POST", "/classes", _create),
    "ontology.concept_changed": ("PATCH", "/classes", _update),
    "ontology.concept_removed": ("POST", "/classes/remove", _remove),
    "ontology.step_linked": ("POST", "/links", _step),
    "ontology.step_unlinked": ("POST", "/links/unlink", _unlink),
    "ontology.thesaurus_mapped": ("POST", "/concept-mapping", _thesaurus),
    "ontology.thesaurus_unmapped": ("POST", "/concept-mapping/remove", _unmap),
    "ontology.seed_promoted": ("POST", "/seeds/promote", _promote),
    "ontology.seed_demoted": ("POST", "/seeds/demote", _demote),
    "ontology.goal_linked": ("POST", "/goal-links", _goal),
    "ontology.goal_unlinked": ("POST", "/goal-links/remove", _unlink_goal),
}


@pytest.mark.parametrize("action", CASES)
def test_a_change_is_recorded_once_and_a_repeat_or_a_refusal_is_not(
    graph: Graph, join, action: str
) -> None:
    verb, path, prepare = CASES[action]
    body, said = prepare(graph)
    before, known = graph.triples(), len(graph.events())

    # Refused: a stakeholder who owns no function may change nothing here.
    join(graph.client, graph.id, STAKEHOLDER, ["it"])
    assert graph.raw(verb, path, STAKEHOLDER, **body).status_code == 403
    assert graph.triples() == before
    assert len(graph.events()) == known

    reply = graph.ok(verb, path, **body)
    after = graph.triples()
    assert after != before
    events = graph.events()[known:]
    assert [event.action for event in events] == [action]
    (event,) = events
    assert (event.actor_id, event.actor_name) == ("user-consultant", "Olga")
    assert event.detail == said
    uri = body.get("uri") or body.get("classUri") or reply.json().get("uri")
    about = ("concept", uri) if uri else ("ontology", STREAM)
    assert (event.artefact_type, event.artefact_id) == about

    # Again: whether it is accepted or refused, nothing changes, so nothing is said.
    graph.raw(verb, path, **body)
    assert graph.triples() == after
    assert len(graph.events()) == known + 1


def test_every_route_that_can_change_the_graph_has_a_case() -> None:
    prefix = f"{ontology_router.router.prefix}/{{engagement_id}}/{{stream_type}}"
    routes = {
        (method, route.path.removeprefix(prefix))
        for route in ontology_router.router.routes
        for method in route.methods
        if method != "GET"
    }
    tried = {(verb, path) for verb, path, _ in CASES.values()}
    assert routes == {*tried, ("POST", "/validate")}


def test_checking_a_process_changes_and_records_nothing(graph: Graph) -> None:
    graph.ok("GET", "")
    before = graph.triples()
    graph.ok("POST", "/validate")
    assert (graph.triples(), graph.events()) == (before, [])


def test_opening_a_process_for_the_first_time_is_nobody_s_change(graph: Graph) -> None:
    graph.ok("GET", "")
    assert graph.triples()
    assert graph.events() == []


def test_a_reload_replaces_the_concepts_and_is_recorded(graph: Graph) -> None:
    graph.ok("GET", "")
    graph.add("Claim")
    graph.ok("POST", "/initialize?force=true")
    assert "Claim" not in {o for *_, o in graph.triples()}
    event = graph.events()[-1]
    assert (event.action, event.artefact_type) == ("ontology.reloaded", "ontology")
    assert (event.artefact_id, event.detail) == (STREAM, {"streamType": STREAM})


def test_a_step_taken_from_another_concept_names_that_concept(graph: Graph) -> None:
    step = graph.step()
    for name in ("Claim", "Policy"):
        graph.add(name)
        graph.ok("POST", "/links", classUri=graph.uris[name], bpmnElementId=step["id"])
    first, second = graph.events()[-3], graph.events()[-1]
    assert (first.action, second.action) == ("ontology.step_linked",) * 2
    assert "takenFrom" not in first.detail
    assert second.detail["concept"] == "Policy"
    assert second.detail["takenFrom"] == "Claim"


def test_an_entry_says_only_what_changed(graph: Graph) -> None:
    uri = graph.add("Claim")
    graph.ok("PATCH", "/classes", uri=uri, functionUnit="sales")
    graph.ok("PATCH", "/classes", uri=uri, functionUnit="")
    graph.ok("PATCH", "/classes", uri=uri, functionUnit="")
    graph.ok("PATCH", "/classes", uri=uri, label="Case")
    changes = [event.detail["change"] for event in graph.events()[1:]]
    assert changes == [
        "function: none → sales",
        "function: sales → none",
        "name: Claim → Case",
    ]


def test_the_goal_of_another_engagement_is_not_named(graph: Graph) -> None:
    created = graph.client.post(
        "/api/v1/engagements",
        json={"name": "PB-175", "client": "Rival", "industry": "generic"},
        headers=HEADERS,
    )
    other = Graph(graph.client, created.json()["id"])
    theirs = other.goal()
    uri = graph.add("Claim")
    graph.ok("POST", "/goal-links", classUri=uri, teleologyRowId=theirs)
    assert graph.events()[-1].detail["goal"] == theirs
    graph.client.delete(f"/api/v1/engagements/{other.id}", headers=HEADERS)


def test_a_change_that_cannot_be_recorded_says_so(
    graph: Graph, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The graph and the audit trail are two databases, so one can fail alone."""
    uri = graph.add("Claim")
    known, before = len(graph.events()), graph.triples()
    mark = uuid.uuid4().hex

    def _full(*args: object, **kwargs: object) -> None:
        raise OSError(f"disk full {mark}")

    monkeypatch.setattr(ontology_router, "record_audit", _full)
    caplog.set_level(logging.ERROR)
    reply = graph.raw("PATCH", "/classes", uri=uri, label="Case")
    assert reply.status_code == 500
    assert reply.json()["detail"] == {
        "message": "The change was saved, but it could not be written to the audit "
        "trail. Reload the page to see the change, and tell the person who looks "
        "after the studio.",
        "saved": True,
    }
    assert graph.triples() != before
    assert len(graph.events()) == known
    logged = "\n".join(caplog.messages)
    for part in ("ontology.concept_changed", uri, "Claim → Case", "Olga"):
        assert part in logged
    assert mark in caplog.text


@pytest.mark.parametrize("action", CASES)
def test_a_change_that_cannot_be_read_back_is_recorded_too(
    graph: Graph, monkeypatch: pytest.MonkeyPatch, action: str
) -> None:
    verb, path, prepare = CASES[action]
    body, said = prepare(graph)
    known, before = len(graph.events()), graph.triples()
    fuseki = ontology_router.fuseki
    write, query, written = fuseki.update, fuseki.query, []
    put = fuseki._put_ttl

    async def _update(sparql: str) -> None:
        await write(sparql)
        written.append(sparql)

    async def _put(graph_uri: str, ttl: str, context: str) -> None:
        await put(graph_uri, ttl, context)
        if action == "ontology.loaded":
            written.append(ttl)

    async def _query(sparql: str) -> dict:
        if written:
            raise ontology_router.FusekiError("gone")
        return await query(sparql)

    with monkeypatch.context() as cut:
        cut.setattr(fuseki, "update", _update)
        cut.setattr(fuseki, "_put_ttl", _put)
        cut.setattr(fuseki, "query", _query)
        assert graph.raw(verb, path, **body).status_code == 502
    assert graph.triples() != before
    (event,) = graph.events()[known:]
    assert (event.action, event.detail) == (action, said)


def test_a_load_that_fails_leaves_the_concepts_and_records_nothing(
    graph: Graph, monkeypatch: pytest.MonkeyPatch
) -> None:
    graph.ok("GET", "")
    graph.add("Claim")
    before, known = graph.triples(), len(graph.events())
    monkeypatch.setattr(
        type(ontology_router.fuseki),
        "baseline_path",
        staticmethod(lambda *args: BROKEN_TTL),
    )
    reply = graph.raw("POST", "/initialize?force=true")
    assert reply.status_code == 400, reply.text
    assert graph.triples() == before
    assert len(graph.events()) == known


def test_a_shared_concept_stays_while_another_one_uses_it(graph: Graph) -> None:
    for name in ("Claim", "Policy"):
        body = {"classUri": graph.add(name), "conceptUri": CONCEPT_URI}
        graph.ok("POST", "/concept-mapping", **body)
        graph.ok("POST", "/seeds/promote", **body)
    seeds = ontology_router.fuseki.seeds_graph_uri(graph.id)

    def shared() -> int:
        return len([t for t in graph.triples() if t[0] == seeds])

    assert shared() > 0
    for name, left in (("Claim", True), ("Policy", False)):
        body = {"classUri": graph.uris[name], "conceptUri": CONCEPT_URI}
        graph.ok("POST", "/seeds/demote", **body)
        assert (shared() > 0) is left


def test_a_step_that_two_concepts_had_is_recorded_when_it_leaves_one(
    graph: Graph,
) -> None:
    """The linked one had it already, so the concept itself looks unchanged."""
    step = graph.step()["id"]
    uri, other = graph.add("Claim"), graph.add("Policy")
    graph.ok("POST", "/links", classUri=uri, bpmnElementId=step)
    stream = ontology_router.fuseki.graph_uri(graph.id, STREAM)
    asyncio.run(
        ontology_router.fuseki.update(
            f"INSERT DATA {{ GRAPH <{stream}> {{ <{other}> "
            f'<http://ots.local/ontology/linkedBpmnElement> "{step}" }} }}'
        )
    )
    known = len(graph.events())
    graph.ok("POST", "/links", classUri=uri, bpmnElementId=step)
    (event,) = graph.events()[known:]
    assert event.detail["takenFrom"] == "Policy"
