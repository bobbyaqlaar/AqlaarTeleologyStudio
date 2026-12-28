"""Plan S16 (F3): a consultant adds a business concept, and can correct it.

Everything goes through the routes against a live Fuseki and is read back with
GET. The owner's answers of 2026-12-28 are pinned here: a name is refused in any
process of the engagement, and the engagement's own functions are accepted.
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from fastapi.testclient import TestClient

import ontology_router
from fuseki_client import FusekiClient, FusekiError
from main import app

HEADERS = {"X-OTS-Role": "consultant"}
STAKEHOLDER = {"X-OTS-User-Id": "s16-sam", "X-OTS-User-Role": "stakeholder"}
CUSTOM = "custom-claims-intake"
OWN_FUNCTION = "custom-claims-desk"
SEED = "Business concept"


@pytest.fixture
def client() -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


def _configure(client, eng: dict, *, o2c_enabled: bool = True) -> None:
    reply = client.patch(
        f"/api/v1/engagements/{eng['id']}/config",
        json={
            "industry": "generic",
            "enterpriseFunctions": [
                *eng["enterpriseFunctions"],
                {"id": OWN_FUNCTION, "label": "Claims desk", "isCustom": True},
            ],
            "valueStreams": [
                {
                    "type": "o2c",
                    "label": "Order to Cash",
                    "enabled": o2c_enabled,
                    "origin": "native",
                },
                {
                    "type": CUSTOM,
                    "label": "Claims Intake",
                    "enabled": True,
                    "origin": "custom",
                    "sourceIndustry": None,
                },
                # Off, so that each test fills two graphs in Fuseki and not five.
                *(
                    {"type": stream, "label": stream, "enabled": False}
                    for stream in ("p2p", "c2m", "h2r", "t2r")
                ),
            ],
            "autoLoadTemplates": True,
        },
        headers=HEADERS,
    )
    assert reply.status_code == 200, reply.text


@pytest.fixture
def engagement(client):
    created = client.post(
        "/api/v1/engagements",
        json={"name": "S16", "client": "Zeta", "industry": "generic"},
        headers=HEADERS,
    )
    assert created.status_code == 200, created.text
    eng = created.json()
    _configure(client, eng)
    yield eng
    gone = client.delete(f"/api/v1/engagements/{eng['id']}", headers=HEADERS)
    assert gone.status_code == 204, gone.text


@pytest.fixture
def eng(engagement) -> str:
    return engagement["id"]


def _url(eng: str, stream: str = CUSTOM) -> str:
    return f"/api/v1/ontology/{eng}/{stream}"


def _concepts(client, eng: str, stream: str = CUSTOM) -> dict[str, dict]:
    reply = client.get(_url(eng, stream), headers=HEADERS)
    assert reply.status_code == 200, reply.text
    return {item["label"]: item for item in reply.json()["classes"]}


def _add(client, eng: str, label: str, stream: str = CUSTOM, **fields):
    return client.post(
        f"{_url(eng, stream)}/classes",
        json={"label": label, **fields},
        headers=HEADERS,
    )


def _save(client, eng: str, uri: str, stream: str = CUSTOM, **fields):
    return client.patch(
        f"{_url(eng, stream)}/classes", json={"uri": uri, **fields}, headers=HEADERS
    )


def _messages(reply) -> list[str]:
    assert reply.status_code == 422, reply.text
    return [item["message"] for item in reply.json()["detail"]["violations"]]


# --- Adding -----------------------------------------------------------------


def test_a_custom_stream_accepts_a_second_concept(client, eng) -> None:
    assert set(_concepts(client, eng)) == {SEED}
    assert _add(client, eng, "Endorsement").status_code == 200
    assert _add(client, eng, "Rider").status_code == 200
    assert set(_concepts(client, eng)) == {SEED, "Endorsement", "Rider"}


def test_a_new_class_is_created_and_readable(client, eng) -> None:
    reply = _add(client, eng, "Endorsement", functionUnit="sales")
    assert reply.status_code == 200, reply.text
    stored = _concepts(client, eng)["Endorsement"]
    assert reply.json() == stored
    assert stored["functionUnit"] == "sales"
    assert stored["uri"].startswith("http://ots.local/ontology/Concept_")


def test_the_first_concept_does_not_replace_the_template(client, eng) -> None:
    """Added before anyone opened the process, so its graph was still empty."""
    assert _add(client, eng, "Endorsement", "o2c").status_code == 200
    concepts = _concepts(client, eng, "o2c")
    assert "Endorsement" in concepts
    assert "Establish customer management measures" in concepts


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        (
            {"label": "Endorsement", "functionUnit": "not_a_unit"},
            "The owning function is not in this engagement's directory.",
        ),
        ({"label": "  \n "}, "A business concept needs a name."),
        ({"label": "x" * 201}, "A name can be 200 characters at most."),
    ],
)
def test_a_class_that_fails_shacl_is_rejected(client, eng, fields, message) -> None:
    before = _concepts(client, eng)
    assert _messages(_add(client, eng, **fields)) == [message]
    assert _concepts(client, eng) == before


def test_the_validation_can_fail(client, eng) -> None:
    good = _add(client, eng, "x" * 200)
    bad = _add(client, eng, "Endorsement", functionUnit="not_a_unit")
    assert (good.status_code, bad.status_code) == (200, 422)


def test_a_typed_name_is_stored_as_text(client, eng) -> None:
    name = """He said "x" \\ } . # 'é' <http://a> ?s"""
    assert _add(client, eng, f"  {name}\n\tpolicy ").status_code == 200
    assert set(_concepts(client, eng)) == {SEED, f"{name} policy"}


def test_only_a_consultant_adds(client, eng) -> None:
    joined = client.post(
        f"/api/v1/engagements/{eng}/participants",
        json={
            "userId": "s16-sam",
            "displayName": "S",
            "role": "stakeholder",
            "functionUnits": ["sales"],
        },
        headers=HEADERS,
    )
    assert joined.status_code == 200, joined.text
    reply = client.post(
        f"{_url(eng)}/classes",
        json={"label": "Endorsement", "functionUnit": "sales"},
        headers=STAKEHOLDER,
    )
    assert reply.status_code == 403, reply.text
    assert set(_concepts(client, eng)) == {SEED}


def test_an_unknown_process_name_is_refused(client, eng) -> None:
    reply = _add(client, eng, "Endorsement", "BAD!")
    assert reply.status_code == 400, reply.text
    assert reply.json()["detail"] == "Invalid stream type"


# --- One name, one concept, in the whole engagement ---------------------------


def test_a_name_is_refused_in_the_same_process(client, eng) -> None:
    assert _add(client, eng, "Policy  Endorsement").status_code == 200
    again = _add(client, eng, " policy endorsement ")
    assert again.status_code == 409, again.text
    assert "“Policy Endorsement”" in again.json()["detail"]
    assert "Claims Intake" in again.json()["detail"]
    assert len(_concepts(client, eng)) == 2


def test_a_name_in_another_process_is_refused_even_if_never_opened(client, eng) -> None:
    """O2C's graph is empty here: "not read" must not count as "free"."""
    reply = _add(client, eng, "establish customer management measures")
    assert reply.status_code == 409, reply.text
    detail = reply.json()["detail"]
    assert "“Establish customer management measures”" in detail
    assert "“establish customer management measures (Claims Intake)”" in detail
    assert "Order to Cash" in detail
    assert set(_concepts(client, eng)) == {SEED}


def test_a_name_in_the_clients_own_process_is_refused_elsewhere(client, eng) -> None:
    assert _add(client, eng, "Endorsement").status_code == 200
    reply = _add(client, eng, "Endorsement", "o2c")
    assert reply.status_code == 409, reply.text
    assert "Claims Intake" in reply.json()["detail"]
    assert _add(client, eng, "Endorsement (O2C)", "o2c").status_code == 200


def test_a_process_that_is_switched_off_is_not_compared(client, engagement) -> None:
    eng = engagement["id"]
    _configure(client, engagement, o2c_enabled=False)
    reply = _add(client, eng, "Establish customer management measures")
    assert reply.status_code == 200, reply.text


def test_two_people_adding_one_name_at_once_get_one_concept(client, eng) -> None:
    _concepts(client, eng)
    _concepts(client, eng, "o2c")
    with ThreadPoolExecutor(4) as pool:
        replies = list(
            pool.map(
                lambda i: _add(client, eng, "Endorsement", ("o2c", CUSTOM)[i % 2]),
                range(4),
            )
        )
    assert sorted(r.status_code for r in replies) == [200, 409, 409, 409]
    held = [s for s in ("o2c", CUSTOM) if "Endorsement" in _concepts(client, eng, s)]
    assert len(held) == 1


# --- Save concept ---------------------------------------------------------------


def test_save_renames_and_sets_the_owner(client, eng) -> None:
    uri = _concepts(client, eng)[SEED]["uri"]
    reply = _save(client, eng, uri, label="Claim", functionUnit="finance")
    assert reply.status_code == 200, reply.text
    concepts = _concepts(client, eng)
    assert set(concepts) == {"Claim"}
    assert concepts["Claim"] == reply.json()
    assert concepts["Claim"]["functionUnit"] == "finance"


def test_save_changes_only_what_was_sent(client, eng) -> None:
    uri = _add(client, eng, "Claim", functionUnit="finance").json()["uri"]
    assert _save(client, eng, uri, label="Claims").status_code == 200
    assert _concepts(client, eng)["Claims"]["functionUnit"] == "finance"
    assert _save(client, eng, uri, functionUnit="sales").status_code == 200
    assert _concepts(client, eng)["Claims"]["functionUnit"] == "sales"
    assert _save(client, eng, uri, functionUnit="").status_code == 200
    assert _concepts(client, eng)["Claims"]["functionUnit"] is None


def test_save_refuses_a_taken_name_and_changes_nothing(client, eng) -> None:
    uri = _add(client, eng, "Claim", functionUnit="finance").json()["uri"]
    before = _concepts(client, eng)
    for name, where in (
        (SEED.upper(), "Claims Intake"),
        ("Establish customer management measures", "Order to Cash"),
    ):
        reply = _save(client, eng, uri, label=name, functionUnit="sales")
        assert reply.status_code == 409, reply.text
        assert where in reply.json()["detail"]
    assert _concepts(client, eng) == before


def test_save_can_change_only_the_spelling(client, eng) -> None:
    uri = _add(client, eng, "claim").json()["uri"]
    assert _save(client, eng, uri, label="Claim").status_code == 200
    assert set(_concepts(client, eng)) == {SEED, "Claim"}


def test_save_keeps_a_name_that_was_already_shared(client, eng) -> None:
    """Two custom processes both start with "Business concept"."""
    graph = ontology_router.fuseki.graph_uri(eng, "o2c")
    concept = "<http://ots.local/ontology/Shared>"
    _concepts(client, eng, "o2c")
    asyncio.run(
        ontology_router.fuseki.update(
            "PREFIX owl: <http://www.w3.org/2002/07/owl#> "
            "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> "
            f"INSERT DATA {{ GRAPH <{graph}> {{ {concept} a owl:Class ; "
            f'rdfs:label "{SEED}" }} }}'
        )
    )
    uri = _concepts(client, eng)[SEED]["uri"]
    reply = _save(client, eng, uri, label=SEED, functionUnit="sales")
    assert reply.status_code == 200, reply.text
    assert reply.json()["functionUnit"] == "sales"


def test_save_refuses_a_blank_name(client, eng) -> None:
    uri = _concepts(client, eng)[SEED]["uri"]
    assert _messages(_save(client, eng, uri, label="  ")) == [
        "A business concept needs a name."
    ]
    assert set(_concepts(client, eng)) == {SEED}


@pytest.mark.parametrize(
    "uri",
    [
        "http://a> a <http://b",
        "http://a b",
        "?class",
        "http://ots.local/ontology/x\n",
    ],
)
def test_a_uri_cannot_leave_its_brackets(client, eng, uri) -> None:
    before = _concepts(client, eng)
    assert _save(client, eng, uri, label="Claim").status_code == 400
    assert _concepts(client, eng) == before


def test_a_concept_uri_cannot_leave_its_brackets(client, eng) -> None:
    before = _concepts(client, eng)
    reply = client.post(
        f"{_url(eng)}/concept-mapping",
        json={"classUri": before[SEED]["uri"], "conceptUri": "http://a> , <http://b"},
        headers=HEADERS,
    )
    assert reply.status_code == 400, reply.text
    assert _concepts(client, eng) == before


def test_a_save_that_did_not_land_is_not_a_success(client, eng, monkeypatch) -> None:
    """Another person's rename arrives between the write and the read back."""
    uri = _concepts(client, eng)[SEED]["uri"]

    async def _lost(*_args, **_kwargs) -> None:
        return None

    monkeypatch.setattr(ontology_router.fuseki, "update_class", _lost)
    reply = _save(client, eng, uri, label="Claim")
    assert reply.status_code == 409, reply.text
    assert "Try again" in reply.json()["detail"]


# --- The engagement's own functions ------------------------------------------------


def test_an_own_function_can_own_a_concept(client, eng) -> None:
    added = _add(client, eng, "Claim", functionUnit=OWN_FUNCTION)
    assert added.status_code == 200, added.text
    seed = _concepts(client, eng)[SEED]["uri"]
    assert _save(client, eng, seed, functionUnit=OWN_FUNCTION).status_code == 200
    checked = client.post(f"{_url(eng)}/validate", headers=HEADERS)
    assert checked.json() == {"valid": True, "violations": []}


def test_another_clients_function_is_still_refused(client, eng) -> None:
    refused = ["The owning function is not in this engagement's directory."]
    reply = _add(client, eng, "Claim", functionUnit="custom-someone-else")
    assert _messages(reply) == refused
    seed = _concepts(client, eng)[SEED]["uri"]
    reply = _save(client, eng, seed, functionUnit="custom-someone-else")
    assert _messages(reply) == refused


# --- Unavailable is not refused ------------------------------------------------------


@pytest.mark.parametrize(
    "error", [httpx.ConnectError("refused"), httpx.ReadTimeout("slow")]
)
def test_a_store_that_does_not_answer_is_503(client, eng, monkeypatch, error) -> None:
    uri = _concepts(client, eng)[SEED]["uri"]

    async def _fail(*_args, **_kwargs):
        raise error

    with monkeypatch.context() as patch:
        patch.setattr(httpx.AsyncClient, "post", _fail)
        patch.setattr(httpx.AsyncClient, "get", _fail)
        replies = [
            _add(client, eng, "Claim"),
            _save(client, eng, uri, label="Claim"),
            client.get(_url(eng), headers=HEADERS),
        ]
    assert [r.status_code for r in replies] == [503, 503, 503]
    assert {r.json()["detail"] for r in replies} == {"The data service did not answer."}
    assert set(_concepts(client, eng)) == {SEED}


def test_a_template_that_cannot_be_loaded_is_503(monkeypatch) -> None:
    async def _fail(*_args, **_kwargs):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(httpx.AsyncClient, "put", _fail)
    with pytest.raises(FusekiError) as caught:
        asyncio.run(FusekiClient().load_baseline("urn:test", "o2c"))
    assert caught.value.status_code == 503
