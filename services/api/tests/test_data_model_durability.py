"""PB-155: the data model is stored, and what is stored stays right.

The restart test is opt-in because it restarts a container. Everything else runs
against the live Fuseki, in this run's own dataset (`conftest.py`).
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import time
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from fastapi.testclient import TestClient

import fuseki_client as fc
import process_model_router
from main import app

HEADERS = {"X-OTS-Role": "consultant"}
CONTAINER = os.getenv("OTS_RESTART_FUSEKI_CONTAINER")


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def engagement_id(client: TestClient):
    created = client.post(
        "/api/v1/engagements",
        json={"name": "PB-155", "client": "Zeta", "industry": "generic"},
        headers=HEADERS,
    )
    assert created.status_code == 200, created.text
    yield created.json()["id"]
    client.delete(f"/api/v1/engagements/{created.json()['id']}", headers=HEADERS)


@pytest.mark.skipif(
    not CONTAINER,
    reason="RESTART TEST NOT RUN: set OTS_RESTART_FUSEKI_CONTAINER to a container "
    "it may restart, and FUSEKI_URL to that container",
)
def test_an_added_concept_is_there_after_fuseki_restarts(
    client: TestClient, engagement_id: str
) -> None:
    base = f"/api/v1/ontology/{engagement_id}/o2c"
    added = client.post(
        f"{base}/classes", json={"label": "Survives a restart"}, headers=HEADERS
    )
    assert added.status_code == 200, added.text

    subprocess.run(["docker", "restart", CONTAINER], check=True, capture_output=True)
    deadline = time.monotonic() + 90
    while not asyncio.run(fc.FusekiClient().ping()):
        assert time.monotonic() < deadline, "Fuseki did not come back"
        time.sleep(0.5)

    after = client.get(base, headers=HEADERS)
    assert after.status_code == 200, after.text
    assert added.json()["uri"] in {item["uri"] for item in after.json()["classes"]}


@pytest.fixture
def store() -> fc.FusekiClient:
    client = fc.FusekiClient()
    asyncio.run(client.ensure_dataset())
    return client


def test_the_dataset_is_kept_on_disk(store: fc.FusekiClient) -> None:
    """Only a stored (TDB2) dataset can be compacted; an in-memory one answers 400."""
    reply = httpx.post(
        f"{fc.FUSEKI_URL}/$/compact/{fc.FUSEKI_DATASET}",
        auth=(fc.FUSEKI_USER, fc.FUSEKI_PASSWORD),
        timeout=30,
    )
    assert reply.status_code == 200, reply.text


def test_the_suite_does_not_write_to_the_real_dataset() -> None:
    assert fc.FUSEKI_DATASET == f"ots-test-{os.getpid()}"


def test_only_finished_runs_lose_their_dataset() -> None:
    from conftest import DATASET_RUN, finished_runs

    ended = subprocess.Popen(["true"])
    ended.wait()
    mine, theirs = f"ots-test-{os.getpid()}", f"ots-test-{ended.pid}"
    running = f"ots-test-{os.getppid()}"
    names = [f"/{n}" for n in (mine, theirs, running, "ots-tdb2", "ots", "ots-e2e")]
    assert finished_runs(names, DATASET_RUN) == [mine, theirs]


THESAURUS = """@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
<http://ots.local/thesaurus/pb155/1> a skos:Concept ; skos:prefLabel "{label}" .
"""


def test_a_thesaurus_follows_its_file(
    store: fc.FusekiClient, tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(fc, "THESAURUS_DIR", tmp_path)
    puts: list[str] = []
    put_ttl = store._put_ttl

    async def counted(graph_uri: str, ttl: str, context: str) -> None:
        puts.append(graph_uri)
        await put_ttl(graph_uri, ttl, context)

    monkeypatch.setattr(store, "_put_ttl", counted)

    def labels() -> list[str]:
        found = asyncio.run(store.search_thesaurus("pb155", "order"))
        return [item["label"] for item in found]

    # Loaded before PB-155: content, and nothing that says which version.
    graph = store.thesaurus_graph_uri("pb155")
    asyncio.run(put_ttl(graph, THESAURUS.format(label="Oldest order"), "test"))

    (tmp_path / "pb155.ttl").write_text(THESAURUS.format(label="First order"))
    assert labels() == ["First order"]
    assert labels() == ["First order"]
    assert len(puts) == 1, "a current copy was loaded again"

    (tmp_path / "pb155.ttl").write_text(THESAURUS.format(label="Second order"))
    assert labels() == ["Second order"]
    assert len(puts) == 2


def test_another_engagements_types_do_not_count(store: fc.FusekiClient) -> None:
    ns = "http://ots.local/ontology/Pb155"
    sub = "<http://www.w3.org/2000/01/rdf-schema#subClassOf>"
    broader = "<http://www.w3.org/2004/02/skos/core#broader>"

    async def scenario() -> dict[str, set[str]]:
        for graph, triple in (
            (store.graph_uri("pb155-a", "o2c"), f"<{ns}Child> {sub} <{ns}Mine> ."),
            (store.graph_uri("pb155-ab", "o2c"), f"<{ns}Child> {sub} <{ns}Theirs> ."),
            (
                store.thesaurus_graph_uri("pb155-t"),
                f"<{ns}Child> {broader} <{ns}Shared> .",
            ),
        ):
            await store._put_ttl(graph, triple, "test")
        return await store.ancestor_map("pb155-a", [f"{ns}Child"])

    assert asyncio.run(scenario()) == {f"{ns}Child": {f"{ns}Mine", f"{ns}Shared"}}


def test_the_process_model_asks_about_its_own_engagement(
    client: TestClient, engagement_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    ancestors = AsyncMock(return_value={})
    monkeypatch.setattr(process_model_router.fuseki, "ancestor_map", ancestors)
    reply = client.get(f"/api/v1/process-model/{engagement_id}/o2c", headers=HEADERS)
    assert reply.status_code == 200, reply.text
    assert ancestors.await_args.args[0] == engagement_id


def test_opening_a_process_never_replaces_what_is_stored(
    client: TestClient, engagement_id: str, store: fc.FusekiClient
) -> None:
    """A model with concepts and no relationships used to get the template back."""
    uri = "http://ots.local/ontology/Pb155Only"
    asyncio.run(
        store._put_ttl(
            store.graph_uri(engagement_id, "o2c"),
            f"<{uri}> a <http://www.w3.org/2002/07/owl#Class> .",
            "test",
        )
    )
    opened = client.get(f"/api/v1/ontology/{engagement_id}/o2c", headers=HEADERS)
    assert [item["uri"] for item in opened.json()["classes"]] == [uri]


@pytest.mark.parametrize(
    ("outcome", "said"),
    [
        (["urn:x"], "cleared graphs of deleted engagements: %s"),
        ([], None),
        (fc.FusekiError("down", 503), "graphs of deleted engagements not cleared"),
    ],
)
def test_startup_clears_what_deletes_left_and_survives_a_failure(
    outcome: list[str] | Exception, said: str | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    import main

    clear = AsyncMock(side_effect=[outcome])
    # Startup runs alembic, which replaces the log handlers, caplog's included.
    warning = Mock()
    monkeypatch.setattr(main, "clear_graphs_left_behind", clear)
    monkeypatch.setattr(main.logger, "warning", warning)
    with TestClient(main.app):
        clear.assert_awaited_once()
    assert [call.args[0] for call in warning.call_args_list] == ([said] if said else [])
