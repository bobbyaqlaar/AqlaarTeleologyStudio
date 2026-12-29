"""Plan S16 (F3): a consultant adds a business concept, and can correct it.
PB-156: and can remove it, while nothing links to it.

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
from bpmn_utils import extract_tasks
from db import get_session, now_iso
from db_models import ActorRow, ConnectorMappingRow, MethodParamRow, MethodRow
from fuseki_client import ADDED_CONCEPT_PREFIX, BASELINE_DIR, FusekiClient, FusekiError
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


def test_only_a_consultant_adds(client, eng, join) -> None:
    join(client, eng, STAKEHOLDER, ["sales"])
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


# --- Removing (PB-156) ----------------------------------------------------------------

APQC = "http://ots.local/thesaurus/apqc/10.3"
SCHEMA_PRODUCT = "http://ots.local/thesaurus/schema/Product"


def _remove(client, eng: str, uri: str, stream: str = CUSTOM, headers=HEADERS):
    return client.post(
        f"{_url(eng, stream)}/classes/remove", json={"uri": uri}, headers=headers
    )


def _post(client, eng: str, path: str, stream: str = CUSTOM, **body):
    reply = client.post(f"{_url(eng, stream)}/{path}", json=body, headers=HEADERS)
    assert reply.status_code == 200, reply.text
    return reply


def _about(uri: str) -> list[dict]:
    """Every triple in the store that names the concept, in any graph."""
    result = asyncio.run(
        ontology_router.fuseki.query(
            f"SELECT ?s ?p ?o WHERE {{ GRAPH ?g {{ ?s ?p ?o }} "
            f"FILTER(?s = <{uri}> || ?o = <{uri}>) }}"
        )
    )
    return result["results"]["bindings"]


def _step() -> dict[str, str]:
    path = ontology_router.fuseki.baseline_path("o2c").with_suffix(".bpmn")
    return extract_tasks(path.read_text(encoding="utf-8"))[0]


def _goal_row(client, eng: str, stream: str) -> str:
    rows = client.get(f"/api/v1/teleology/{eng}", headers=HEADERS).json()["rows"]
    row_id = next(row["id"] for row in rows if row["streamType"] == stream)
    saved = client.patch(
        f"/api/v1/teleology/{eng}/rows/{row_id}",
        json={"goals": ["Settle claims in a day"]},
        headers=HEADERS,
    )
    assert saved.status_code == 200, saved.text
    return row_id


def test_an_added_concept_is_removed_and_leaves_nothing(client, eng) -> None:
    kept = _add(client, eng, "Rider").json()
    uri = _add(client, eng, "Claim", functionUnit="finance").json()["uri"]
    assert _about(uri)
    reply = _remove(client, eng, uri)
    assert reply.status_code == 204, reply.text
    assert _about(uri) == []
    concepts = _concepts(client, eng)
    assert set(concepts) == {SEED, "Rider"}
    assert concepts["Rider"] == kept
    # The name is free again.
    assert _add(client, eng, "Claim").status_code == 200


def test_the_api_says_which_concepts_were_added(client, eng) -> None:
    added = _add(client, eng, "Claim").json()
    assert added["addedByConsultant"] is True
    concepts = _concepts(client, eng)
    assert concepts["Claim"]["addedByConsultant"] is True
    assert concepts[SEED]["addedByConsultant"] is False


@pytest.mark.parametrize("stream", [CUSTOM, "o2c"])
def test_a_concept_that_came_with_the_process_stays(client, eng, stream) -> None:
    before = _concepts(client, eng, stream)
    concept = next(iter(before.values()))
    reply = _remove(client, eng, concept["uri"], stream)
    assert reply.status_code == 409, reply.text
    assert "came with the process" in reply.json()["detail"]
    assert _concepts(client, eng, stream) == before


def test_no_template_uses_the_uri_of_an_added_concept() -> None:
    templates = list(BASELINE_DIR.rglob("*.ttl"))
    assert len(templates) >= 65
    for path in templates:
        text = path.read_text(encoding="utf-8")
        assert ADDED_CONCEPT_PREFIX not in text, path
        assert "ots:Concept_" not in text, path


def test_a_linked_concept_stays_and_every_link_is_named(client, eng) -> None:
    uri = _add(client, eng, "Claim", "o2c").json()["uri"]
    step = _step()
    row_id = _goal_row(client, eng, "o2c")
    _post(client, eng, "links", "o2c", classUri=uri, bpmnElementId=step["id"])
    _post(client, eng, "goal-links", "o2c", classUri=uri, teleologyRowId=row_id)
    concept = {"classUri": uri, "conceptUri": SCHEMA_PRODUCT}
    _post(client, eng, "concept-mapping", "o2c", **concept)
    _post(client, eng, "seeds/promote", "o2c", **concept)

    before = _concepts(client, eng, "o2c")
    refused = _remove(client, eng, uri, "o2c")
    assert refused.status_code == 409, refused.text
    assert refused.json()["detail"] == (
        "“Claim” is in use. "
        f"Process steps: “{step['name']}” (unlink under Links). "
        "Goals: “Settle claims in a day” (unlink under Links). "
        "Thesaurus concepts: “schema/Product” (remove the mapping). "
        "Engagement seeds: “Product” (demote)."
    )
    assert _concepts(client, eng, "o2c") == before

    # Each link alone is enough to refuse, and the last one gone lets it go.
    undo = [
        ("links/unlink", {"classUri": uri, "bpmnElementId": step["id"]}),
        ("goal-links/remove", {"classUri": uri, "teleologyRowId": row_id}),
        ("seeds/demote", concept),
        ("concept-mapping/remove", concept),
    ]
    for path, body in undo:
        assert _remove(client, eng, uri, "o2c").status_code == 409
        _post(client, eng, path, "o2c", **body)
    assert _remove(client, eng, uri, "o2c").status_code == 204
    assert _about(uri) == []


@pytest.mark.parametrize(
    ("path", "undo", "says"),
    [
        ("links", "links/unlink", "Process steps"),
        ("goal-links", "goal-links/remove", "Goals"),
        ("concept-mapping", "concept-mapping/remove", "Thesaurus concepts"),
    ],
)
def test_one_link_of_any_kind_is_enough(client, eng, path, undo, says) -> None:
    uri = _add(client, eng, "Claim", "o2c").json()["uri"]
    body = {
        "links": lambda: {"bpmnElementId": _step()["id"]},
        "goal-links": lambda: {"teleologyRowId": _goal_row(client, eng, "o2c")},
        "concept-mapping": lambda: {"conceptUri": APQC},
    }[path]()
    _post(client, eng, path, "o2c", classUri=uri, **body)
    refused = _remove(client, eng, uri, "o2c")
    assert refused.status_code == 409, refused.text
    assert says in refused.json()["detail"]
    _post(client, eng, undo, "o2c", classUri=uri, **body)
    assert _remove(client, eng, uri, "o2c").status_code == 204


def test_a_seed_whose_mapping_is_gone_says_how_to_get_rid_of_it(client, eng) -> None:
    uri = _add(client, eng, "Claim").json()["uri"]
    concept = {"classUri": uri, "conceptUri": SCHEMA_PRODUCT}
    _post(client, eng, "concept-mapping", **concept)
    _post(client, eng, "seeds/promote", **concept)
    _post(client, eng, "concept-mapping/remove", **concept)
    refused = _remove(client, eng, uri)
    assert refused.status_code == 409, refused.text
    assert refused.json()["detail"] == (
        "“Claim” is in use. Engagement seeds: “Product” "
        "(map its thesaurus concept again, then demote)."
    )


def test_another_concept_that_points_at_it_keeps_it(client, eng) -> None:
    """No screen makes such a link; a kind nobody thought of must refuse too."""
    uri = _add(client, eng, "Claim").json()["uri"]
    seed = _concepts(client, eng)[SEED]["uri"]
    graph = ontology_router.fuseki.graph_uri(eng, CUSTOM)
    triples = [
        f"<{seed}> <http://ots.local/ontology/precedes> <{uri}>",
        f"<{uri}> <http://ots.local/ontology/somethingNew> <{seed}>",
    ]
    for triple in triples:
        data = f"DATA {{ GRAPH <{graph}> {{ {triple} }} }}"
        asyncio.run(ontology_router.fuseki.update(f"INSERT {data}"))
        refused = _remove(client, eng, uri)
        assert refused.status_code == 409, refused.text
        assert f"Other links: “{seed.rsplit('/', 1)[-1]}”" in refused.json()["detail"]
        asyncio.run(ontology_router.fuseki.update(f"DELETE {data}"))
    assert _remove(client, eng, uri).status_code == 204


def test_a_process_variable_of_this_type_keeps_it(client, eng) -> None:
    uri = _add(client, eng, "Claim").json()["uri"]
    base = f"/api/v1/process-model/{eng}/{CUSTOM}/globals"
    added = client.post(
        base, json={"name": "openClaim", "conceptUri": uri}, headers=HEADERS
    )
    assert added.status_code == 200, added.text
    refused = _remove(client, eng, uri)
    assert refused.status_code == 409, refused.text
    assert "Process model: “openClaim”" in refused.json()["detail"]
    global_id = added.json()["globals"][0]["id"]
    assert client.delete(f"{base}/{global_id}", headers=HEADERS).status_code == 200
    assert _remove(client, eng, uri).status_code == 204


def test_a_method_parameter_of_this_type_keeps_it(client, eng) -> None:
    uri = _add(client, eng, "Claim").json()["uri"]
    with get_session() as session:
        session.add(
            ActorRow(
                id=f"actor-{eng}",
                engagement_id=eng,
                name="Clerk",
                function_unit="sales",
                created_at=now_iso(),
            )
        )
        session.flush()
        session.add(
            MethodRow(
                id=f"method-{eng}",
                actor_id=f"actor-{eng}",
                engagement_id=eng,
                name="Assess",
                created_at=now_iso(),
            )
        )
        session.flush()
        session.add(
            MethodParamRow(
                id=f"param-{eng}",
                method_id=f"method-{eng}",
                direction="input",
                name="claim",
                concept_uri=uri,
            )
        )
        session.commit()
    refused = _remove(client, eng, uri)
    assert refused.status_code == 409, refused.text
    assert "Process model: “Assess: claim”" in refused.json()["detail"]


@pytest.mark.parametrize("short", [False, True])
def test_a_connector_field_mapped_to_it_keeps_it(client, eng, short) -> None:
    uri = _add(client, eng, "Claim").json()["uri"]
    mapping_id = f"map-{eng}-{short}"
    with get_session() as session:
        session.add(
            ConnectorMappingRow(
                id=mapping_id,
                engagement_id=eng,
                connector_type="jira",
                source_field="Issue.claim",
                target_field=f"ots:{uri.rsplit('/', 1)[-1]}" if short else uri,
                target_type="owl_class",
                target_label="Claim",
                stream_type=CUSTOM,
            )
        )
        session.commit()
    refused = _remove(client, eng, uri)
    assert refused.status_code == 409, refused.text
    assert "Connector fields: “Issue.claim”" in refused.json()["detail"]
    cleared = client.patch(
        f"/api/v1/connectors/{eng}/mappings/{mapping_id}",
        json={"targetField": ""},
        headers=HEADERS,
    )
    assert cleared.status_code == 200, cleared.text
    assert _remove(client, eng, uri).status_code == 204


def test_a_link_to_something_that_is_gone_does_not_keep_it(client, eng) -> None:
    """The Links tab offers no Unlink for these, so they would hold it for good."""
    uri = _add(client, eng, "Claim", "o2c").json()["uri"]
    graph = ontology_router.fuseki.graph_uri(eng, "o2c")
    asyncio.run(ontology_router.fuseki.set_link(graph, uri, "Task_gone"))
    other = _goal_row(client, eng, CUSTOM)
    for row_id in ('tel-"gone', other):
        asyncio.run(ontology_router.fuseki.set_goal_link(graph, uri, row_id))
    assert len(_about(uri)) == 5
    assert _remove(client, eng, uri, "o2c").status_code == 204
    assert _about(uri) == []


def test_a_step_of_another_kind_still_counts(client, eng) -> None:
    """`extract_tasks` reads plain tasks only; a step can become a user task."""
    uri = _add(client, eng, "Claim").json()["uri"]
    graph = ontology_router.fuseki.graph_uri(eng, CUSTOM)
    with get_session() as session:
        row = session.get(ontology_router.ProcessStateRow, (eng, CUSTOM))
        if row is None:
            row = ontology_router.ProcessStateRow(
                engagement_id=eng, stream_type=CUSTOM, bpmn_xml="", updated_at=""
            )
        row.bpmn_xml = (
            '<bpmn:userTask id="Task_1" name="Decide" />'
            '<bpmn:task id="Task_2" name="Check &amp; file" />'
        )
        row.updated_at = now_iso()
        session.add(row)
        session.commit()
    for step_id in ("Task_1", "Task_2"):
        asyncio.run(ontology_router.fuseki.set_link(graph, uri, step_id))
    refused = _remove(client, eng, uri)
    assert refused.status_code == 409, refused.text
    assert "Process steps: “Task_1”, “Check & file” (" in refused.json()["detail"]


def test_a_link_made_during_the_removal_keeps_the_concept(
    client, eng, monkeypatch
) -> None:
    uri = _add(client, eng, "Claim").json()["uri"]
    graph = ontology_router.fuseki.graph_uri(eng, CUSTOM)
    real = ontology_router.fuseki.remove_class

    async def _late(*args, **kwargs) -> None:
        await ontology_router.fuseki.set_concept_mapping(graph, uri, APQC)
        await real(*args, **kwargs)

    monkeypatch.setattr(ontology_router.fuseki, "remove_class", _late)
    reply = _remove(client, eng, uri)
    assert reply.status_code == 409, reply.text
    assert "linked to it just now" in reply.json()["detail"]
    assert _concepts(client, eng)["Claim"]["mappedConcepts"] == [APQC]


def test_a_link_made_after_the_removal_writes_nothing(client, eng) -> None:
    fuseki = ontology_router.fuseki
    graph = fuseki.graph_uri(eng, CUSTOM)
    holder = _add(client, eng, "Rider").json()["uri"]
    asyncio.run(fuseki.set_link(graph, holder, "Task_1"))
    uri = _add(client, eng, "Claim").json()["uri"]
    assert _remove(client, eng, uri).status_code == 204

    asyncio.run(fuseki.set_link(graph, uri, "Task_1"))
    asyncio.run(fuseki.set_goal_link(graph, uri, "tel-1"))
    asyncio.run(fuseki.set_concept_mapping(graph, uri, SCHEMA_PRODUCT))
    assert _about(uri) == []
    # And the step stays with the concept that has it.
    assert _concepts(client, eng)["Rider"]["linkedBpmnElements"] == ["Task_1"]


def test_a_promote_that_arrives_late_leaves_no_seed(client, eng, monkeypatch) -> None:
    fuseki = ontology_router.fuseki
    uri = _add(client, eng, "Claim").json()["uri"]
    assert _remove(client, eng, uri).status_code == 204

    async def _was_mapped(*_args) -> bool:
        return True

    monkeypatch.setattr(fuseki, "_class_has_concept_mapping", _was_mapped)
    asyncio.run(fuseki.promote_seed(eng, CUSTOM, uri, SCHEMA_PRODUCT))
    assert _about(uri) == []
    assert asyncio.run(fuseki.graph_triple_count(fuseki.seeds_graph_uri(eng))) == 0


def test_removing_twice_says_it_is_already_gone(client, eng) -> None:
    uri = _add(client, eng, "Claim").json()["uri"]
    assert _remove(client, eng, uri).status_code == 204
    again = _remove(client, eng, uri)
    assert again.status_code == 404, again.text
    assert again.json()["detail"] == "This concept was already removed."


def test_a_concept_is_not_removed_through_another_process(client, eng) -> None:
    uri = _add(client, eng, "Claim").json()["uri"]
    assert _remove(client, eng, uri, "o2c").status_code == 404
    assert "Claim" in _concepts(client, eng)


def test_only_a_consultant_removes(client, eng, join) -> None:
    uri = _add(client, eng, "Claim", functionUnit="sales").json()["uri"]
    outsider = _remove(client, eng, uri, headers=STAKEHOLDER)
    assert outsider.status_code == 404, outsider.text
    join(client, eng, STAKEHOLDER, ["sales"])
    reply = _remove(client, eng, uri, headers=STAKEHOLDER)
    assert reply.status_code == 403, reply.text
    assert "Claim" in _concepts(client, eng)


def test_a_removal_checks_the_process_and_the_uri(client, eng) -> None:
    uri = _add(client, eng, "Claim").json()["uri"]
    assert _remove(client, eng, uri, "BAD!").status_code == 400
    escaped = _remove(client, eng, f"{uri}> ?p ?o . <{uri}")
    assert (escaped.status_code, escaped.json()["detail"]) == (400, "Invalid URI")
    assert "Claim" in _concepts(client, eng)


def test_a_removal_the_store_does_not_answer_is_503(client, eng, monkeypatch) -> None:
    uri = _add(client, eng, "Claim").json()["uri"]

    async def _fail(*_args, **_kwargs):
        raise httpx.ConnectError("refused")

    with monkeypatch.context() as patch:
        patch.setattr(httpx.AsyncClient, "post", _fail)
        reply = _remove(client, eng, uri)
    assert reply.status_code == 503, reply.text
    assert "Claim" in _concepts(client, eng)
