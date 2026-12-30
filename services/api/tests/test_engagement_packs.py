"""A template pack is copied into an engagement, with its lineage (PB-140).

Everything goes through the routes, and the answers are checked against the
database with SQL, so the checks share no code with the copy.
"""

from __future__ import annotations

import itertools
import re
import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from rdflib import Graph
from rdflib.compare import isomorphic
from sqlalchemy import text
from sqlmodel import Session

import db
import engagement_pack_store
import template_store
from audit import Actor
from test_first_visit_race import _second_visit

from services.api.tests.template_fixtures import (
    GOLDEN_FILE,
    captured_spans,
    mini_raw,
    spans_named,
    split_entities_and_flows,
)
from services.templates.importers.apqc import import_source, source_for
from services.templates.model import Attribute, Axiom, Component, Edge, Pack
from services.templates.pack_file import pack_from_dict
from services.templates.projector import project
from services.templates.publish_gate import DRAFT, LICENCE, MAPPING
from services.templates.validate import validate_pack

ACTOR = Actor(id="test:packs", name="Packs", role="system", function_units=[])
HEADERS = {
    "X-OTS-User-Id": "user-pack-owner",
    "X-OTS-User-Name": "Pat Owner",
    "X-OTS-User-Role": "consultant",
}
CLEAR = {
    "status": "published",
    "licence_verified_at": "2026-12-30T00:00:00+00:00",
    "mapping_draft": False,
}
# Clone table, its template table, and the columns that hold element ids.
TABLES = {
    "engagement_components": ("template_components", set()),
    "engagement_attributes": ("template_attributes", {"component_id"}),
    "engagement_edges": ("template_edges", {"from_id", "to_id"}),
    "engagement_axioms": ("template_axioms", {"anchor_id", "args", "turtle"}),
}


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    from main import app

    yield TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def engagement(client: TestClient) -> str:
    return _engagement(client)


def _engagement(client: TestClient) -> str:
    created = client.post(
        "/api/v1/engagements",
        json={"name": "Packs", "client": "Zeta", "industry": "generic"},
        headers=HEADERS,
    )
    assert created.status_code == 200, created.text
    return created.json()["id"]


def _save(pack: Pack, **facts: object) -> Pack:
    with Session(db.engine) as session:
        return template_store.save_pack(
            session,
            pack.model_copy(update=CLEAR | facts),
            ACTOR,
            template_store.stored_version(session, pack.id),
        ).pack


def _mini(**facts: object) -> Pack:
    return _save(pack_from_dict(mini_raw(f"mini{uuid.uuid4().hex[:8]}")), **facts)


def _split(
    entity_facts: dict | None = None, flow_facts: dict | None = None
) -> tuple[Pack, Pack]:
    """An entity pack, and a flow pack that depends on it."""
    stem = f"split{uuid.uuid4().hex[:8]}"
    entities, flows = split_entities_and_flows(
        mini_raw(stem), f"{stem}-ent", f"{stem}-flow"
    )
    return (
        _save(pack_from_dict(entities), **(entity_facts or {})),
        _save(pack_from_dict(flows), **(flow_facts or {})),
    )


def _url(engagement_id: str, pack_id: str = "", action: str = "") -> str:
    parts = ["/api/v1/engagements", engagement_id, "packs", pack_id, action]
    return "/".join(part for part in parts if part)


def _clone(client: TestClient, engagement_id: str, pack_id: str):  # noqa: ANN202
    return client.post(_url(engagement_id, pack_id, "clone"), headers=HEADERS)


def _cloned(client: TestClient, engagement_id: str, pack_id: str) -> dict:
    answer = client.get(_url(engagement_id, pack_id), headers=HEADERS)
    assert answer.status_code == 200, answer.text
    return answer.json()


def _sql(statement: str, **values: object) -> list[dict]:
    with db.engine.connect() as connection:
        return [dict(r) for r in connection.execute(text(statement), values).mappings()]


def _columns(table: str) -> set[str]:
    rows = _sql(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = :t",
        t=table,
    )
    return {row["column_name"] for row in rows}


def _tables() -> list[str]:
    return [
        row["tablename"]
        for row in _sql("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
    ]


def _counts() -> dict[str, int]:
    found = {t: _sql(f'SELECT count(*) AS n FROM "{t}"')[0]["n"] for t in _tables()}
    assert found["engagements"] and found["template_components"]
    return found


def _work() -> dict[str, str]:
    """A digest of every table but the clone's own and the audit trail."""
    skipped = {"engagement_packs", *TABLES, "audit_events"}
    return {
        table: _sql(
            "SELECT md5(coalesce(string_agg(r, '|' ORDER BY r), '')) AS digest "
            f'FROM (SELECT (to_jsonb(t) - :skip)::text AS r FROM "{table}" t) rows',
            skip="updated_at" if table == "engagements" else "",
        )[0]["digest"]
        for table in _tables()
        if table not in skipped
    }


def _own(column: str, value: object, prefix: str) -> object:
    """What a template's reference must read as in the clone."""
    if value is None:
        return None
    if column == "turtle":
        return value.replace("{{ref:", "{{ref:" + prefix)
    if column == "args":
        return {
            name: {"ref": prefix + arg["ref"]} if "ref" in arg else arg
            for name, arg in value.items()
        }
    return prefix + value


def _assert_faithful(engagement_id: str, pack_id: str) -> None:
    """Every stored column of every element, compared with the template's row."""
    prefix = f"{engagement_id}."
    compared = 0
    for table, (template, id_columns) in TABLES.items():
        shared = _columns(table) & _columns(template)
        assert _columns(template) - shared == {"pack_id"}, template
        copies = {
            row["derived_from"]: row
            for row in _sql(
                f"SELECT c.* FROM {table} c JOIN engagement_packs p "
                "ON p.id = c.engagement_pack_id "
                "WHERE p.engagement_id = :e AND p.pack_id = :p",
                e=engagement_id,
                p=pack_id,
            )
        }
        originals = _sql(f"SELECT * FROM {template} WHERE pack_id = :p", p=pack_id)
        assert set(copies) == {row["id"] for row in originals}
        for original in originals:
            copy = copies[original["id"]]
            assert copy["id"] == prefix + original["id"]
            for column in shared - {"id"} - id_columns:
                assert copy[column] == original[column], (table, column)
            for column in id_columns:
                assert copy[column] == _own(column, original[column], prefix), (
                    table,
                    column,
                )
            compared += 1
    assert compared


def _snake(record: dict, kind: type) -> dict:
    named = {re.sub(r"([A-Z])", r"_\1", k).lower(): v for k, v in record.items()}
    return {name: named[name] for name in kind.model_fields}


def _pack_from_answer(answer: dict) -> Pack:
    """The answer as a pack, so the projector and validator can judge it."""
    kinds = {
        "components": Component,
        "attributes": Attribute,
        "edges": Edge,
        "axioms": Axiom,
    }
    return Pack(
        id=answer["id"],
        name=answer["name"],
        layer=answer["layer"],
        dependencies=[f"{answer['engagementId']}.{d}" for d in answer["dependencies"]],
        **{
            name: [kind(**_snake(item, kind)) for item in answer[name]]
            for name, kind in kinds.items()
        },
    )


# ── the copy ─────────────────────────────────────────────────────────────────


def test_a_clone_is_the_pack_with_its_lineage(
    client: TestClient, engagement: str
) -> None:
    pack = _mini(source="Fixture", source_version="7", attribution="APQC notice")
    pack = _save(pack.model_copy(update={"name": "Second version"}))
    assert pack.version == 2

    answer = _clone(client, engagement, pack.id)

    assert answer.status_code == 201, answer.text
    (summary,) = answer.json()
    assert summary.pop("clonedAt")
    assert summary == {
        "id": f"{engagement}.{pack.id}",
        "engagementId": engagement,
        "packId": pack.id,
        "packVersion": 2,
        "name": "Second version",
        "layer": "core",
        "source": pack.source,
        "sourceVersion": pack.source_version,
        "licence": pack.licence,
        "licenceVerifiedAt": CLEAR["licence_verified_at"],
        "attribution": pack.attribution,
        "dependencies": [],
        "clonedBy": "user-pack-owner",
        "clonedByName": "Pat Owner",
        "componentCount": 18,
        "attributeCount": 5,
        "edgeCount": 24,
        "axiomCount": 2,
    }
    _assert_faithful(engagement, pack.id)

    listed = client.get(_url(engagement), headers=HEADERS)
    assert listed.status_code == 200
    assert listed.json() == answer.json()

    content = _cloned(client, engagement, pack.id)
    assert {k: content[k] for k in answer.json()[0]} == answer.json()[0]
    for part in ("components", "attributes", "edges", "axioms"):
        for item in content[part]:
            assert item["id"] == f"{engagement}.{item['derivedFrom']}"
        assert content[part] and [item["id"] for item in content[part]] == [
            row["id"]
            for row in _sql(
                f"SELECT id FROM engagement_{part} WHERE engagement_pack_id = :p "
                "ORDER BY id",
                p=content["id"],
            )
        ]
    cloned = _pack_from_answer(content)
    assert validate_pack(cloned) == []
    projected = project(cloned).serialize(format="nt")
    assert isomorphic(
        Graph().parse(
            data=projected.replace(f"/c/{engagement}.{pack.id}-", "/c/"), format="nt"
        ),
        Graph().parse(GOLDEN_FILE, format="turtle"),
    )

    events = _sql(
        "SELECT * FROM audit_events WHERE engagement_id = :e AND action = 'pack.cloned'",
        e=engagement,
    )
    (event,) = events
    assert event["actor_id"] == "user-pack-owner"
    assert (event["artefact_type"], event["artefact_id"]) == (
        "engagement_pack",
        f"{engagement}.{pack.id}",
    )
    assert event["detail"] == {
        "packId": pack.id,
        "version": 2,
        "requested": pack.id,
        "components": 18,
        "attributes": 5,
        "edges": 24,
        "axioms": 2,
    }


def test_a_whole_apqc_pack_is_cloned(client: TestClient, engagement: str) -> None:
    pack = _save(import_source(source_for("generic")).pack)

    answer = _clone(client, engagement, pack.id)

    assert answer.status_code == 201, answer.text
    assert answer.json()[0]["componentCount"] == len(pack.components) == 2022
    _assert_faithful(engagement, pack.id)


def test_the_clone_stays_as_it_was_when_the_template_changes(
    client: TestClient, engagement: str
) -> None:
    pack = _mini()
    assert _clone(client, engagement, pack.id).status_code == 201
    before = _cloned(client, engagement, pack.id)

    renamed = [c.model_copy(update={"label": "Changed"}) for c in pack.components]
    _save(pack.model_copy(update={"components": renamed, "axioms": []}))

    assert _cloned(client, engagement, pack.id) == before


# ── dependencies ─────────────────────────────────────────────────────────────


def test_a_pack_brings_the_packs_it_depends_on(
    client: TestClient, engagement: str
) -> None:
    entities, flows = _split()

    answer = _clone(client, engagement, flows.id)

    assert answer.status_code == 201, answer.text
    assert [p["packId"] for p in answer.json()] == [flows.id, entities.id]
    assert answer.json()[0]["dependencies"] == [entities.id]
    assert client.get(_url(engagement), headers=HEADERS).json() == answer.json()
    for pack in (entities, flows):
        _assert_faithful(engagement, pack.id)
    cloned = _pack_from_answer(_cloned(client, engagement, flows.id))
    dependency = _pack_from_answer(_cloned(client, engagement, entities.id))
    assert validate_pack(cloned, [dependency]) == []
    assert {
        row["requested"]
        for row in _sql(
            "SELECT detail->>'requested' AS requested FROM audit_events "
            "WHERE engagement_id = :e AND action = 'pack.cloned'",
            e=engagement,
        )
    } == {flows.id}


def test_a_dependency_already_cloned_is_used_as_it_is(
    client: TestClient, engagement: str
) -> None:
    entities, flows = _split()
    first = _clone(client, engagement, entities.id)
    assert first.status_code == 201

    answer = _clone(client, engagement, flows.id)

    assert answer.status_code == 201, answer.text
    assert [p["packId"] for p in answer.json()] == [flows.id]
    listed = client.get(_url(engagement), headers=HEADERS).json()
    assert {p["packId"] for p in listed} == {entities.id, flows.id}
    assert first.json()[0] in listed


def test_a_dependency_cloned_at_another_version_refuses(
    client: TestClient, engagement: str
) -> None:
    entities, flows = _split()
    assert _clone(client, engagement, entities.id).status_code == 201
    _save(entities.model_copy(update={"name": "Newer entities"}))
    before = _counts()

    answer = _clone(client, engagement, flows.id)

    assert answer.status_code == 409
    assert answer.json()["detail"] == [
        f"{flows.id} needs {entities.id} version 2, and version 1 is already cloned"
    ]
    assert _counts() == before


# ── refusals ─────────────────────────────────────────────────────────────────

FACTS = [
    ("status", "draft", DRAFT),
    ("licence_verified_at", None, LICENCE),
    ("mapping_draft", True, MAPPING),
]
BAD = [c for n in (1, 2, 3) for c in itertools.combinations(FACTS, n)]


@pytest.mark.parametrize("where", ["pack", "dependency"])
@pytest.mark.parametrize("bad", BAD, ids=lambda b: "+".join(f[0] for f in b))
def test_a_refused_clone_names_every_reason_and_writes_nothing(
    client: TestClient, engagement: str, bad: tuple, where: str
) -> None:
    facts = {name: value for name, value, _ in bad}
    if where == "pack":
        entities, flows = _split(flow_facts=facts)
    else:
        entities, flows = _split(entity_facts=facts)
    before = _counts()

    answer = _clone(client, engagement, flows.id)

    prefix = "" if where == "pack" else f"{entities.id}: "
    assert answer.status_code == 409
    assert answer.json()["detail"] == [prefix + reason for _, _, reason in bad]
    assert _counts() == before


@pytest.mark.parametrize("newer", [False, True], ids=["same", "newer"])
def test_a_second_clone_is_refused_and_says_what_is_there(
    client: TestClient, engagement: str, newer: bool
) -> None:
    pack = _mini()
    first = _clone(client, engagement, pack.id)
    assert first.status_code == 201
    if newer:
        assert _save(pack.model_copy(update={"name": "Newer"})).version == 2
    before = _counts()

    answer = _clone(client, engagement, pack.id)

    assert answer.status_code == 409
    assert answer.json()["detail"] == [
        f"{pack.id} version 1 is already cloned, by Pat Owner on "
        f"{first.json()[0]['clonedAt'][:10]}"
    ]
    assert _counts() == before


def test_an_unknown_pack_is_not_found(client: TestClient, engagement: str) -> None:
    missing = _clone(client, engagement, "no-such-pack")
    assert (missing.status_code, missing.json()["detail"]) == (
        404,
        "Template pack not found",
    )
    for method in ("GET", "DELETE"):
        answer = client.request(method, _url(engagement, "nothing"), headers=HEADERS)
        assert (answer.status_code, answer.json()["detail"]) == (
            404,
            "Pack is not cloned into this engagement",
        )


def test_a_clones_own_id_is_not_a_template(client: TestClient, engagement: str) -> None:
    pack = _mini()
    cloned = _clone(client, engagement, pack.id).json()[0]["id"]
    assert _clone(client, _engagement(client), cloned).status_code == 404


def test_who_may_clone_read_and_remove(client: TestClient, join) -> None:  # noqa: ANN001
    # `join` adds people as the default demo consultant.
    created = client.post(
        "/api/v1/engagements",
        json={"name": "Packs", "client": "Zeta", "industry": "generic"},
    )
    engagement_id = created.json()["id"]
    pack = _mini()
    assert client.post(_url(engagement_id, pack.id, "clone")).status_code == 201
    sam = {"X-OTS-User-Id": f"user-{uuid.uuid4().hex[:8]}", "X-OTS-User-Name": "Sam"}
    sam["X-OTS-User-Role"] = "stakeholder"
    join(client, engagement_id, sam)

    calls = [
        ("GET", _url(engagement_id), 200),
        ("GET", _url(engagement_id, pack.id), 200),
        ("POST", _url(engagement_id, pack.id, "clone"), 403),
        ("DELETE", _url(engagement_id, pack.id), 403),
    ]
    for method, url, status in calls:
        assert client.request(method, url, headers=sam).status_code == status, url
        outside = client.request(method, url, headers=HEADERS)
        assert (outside.status_code, outside.json()["detail"]) == (
            404,
            "Engagement not found",
        )
    assert client.get(_url(engagement_id, pack.id)).status_code == 200


# ── other work, removal and delete ───────────────────────────────────────────


def _open_every_screen(client: TestClient, engagement_id: str) -> None:
    """The first visits, which write goals and process rows."""
    for path in (
        f"/api/v1/teleology/{engagement_id}",
        f"/api/v1/process/{engagement_id}/o2c",
    ):
        assert client.get(path, headers=HEADERS).status_code == 200, path


def _updated_at(engagement_id: str) -> str:
    return _sql("SELECT updated_at FROM engagements WHERE id = :e", e=engagement_id)[0][
        "updated_at"
    ]


def test_cloning_and_removing_touch_no_other_work(
    client: TestClient, engagement: str
) -> None:
    other = _engagement(client)
    entities, flows = _split()
    for each in (engagement, other):
        _open_every_screen(client, each)
    assert _clone(client, other, flows.id).status_code == 201
    neighbour = _cloned(client, other, flows.id)
    before = _work()
    assert {"teleology_rows", "process_states", "engagements"} <= set(before)

    changed = [_updated_at(engagement)]
    assert _clone(client, engagement, flows.id).status_code == 201
    assert _work() == before
    changed.append(_updated_at(engagement))

    for pack in (flows, entities):
        gone = client.delete(_url(engagement, pack.id), headers=HEADERS)
        assert gone.status_code == 204, gone.text
        changed.append(_updated_at(engagement))
    assert changed == sorted(set(changed))
    assert _work() == before
    assert client.get(_url(engagement), headers=HEADERS).json() == []
    assert _cloned(client, other, flows.id) == neighbour


def _elements_of(engagement_id: str) -> int:
    return sum(
        _sql(f"SELECT count(*) AS n FROM {t} WHERE id LIKE :p", p=f"{engagement_id}.%")[
            0
        ]["n"]
        for t in ("engagement_packs", *TABLES)
    )


def test_a_pack_another_one_needs_is_not_removed(
    client: TestClient, engagement: str
) -> None:
    entities, flows = _split()
    assert _clone(client, engagement, flows.id).status_code == 201
    before = _counts()

    refused = client.delete(_url(engagement, entities.id), headers=HEADERS)

    assert refused.status_code == 409
    assert refused.json()["detail"] == [f"{flows.id} depends on it"]
    assert _counts() == before


def test_a_removed_pack_leaves_nothing_and_can_be_cloned_again(
    client: TestClient, engagement: str
) -> None:
    pack = _mini()
    assert _clone(client, engagement, pack.id).status_code == 201
    first = _cloned(client, engagement, pack.id)
    assert _elements_of(engagement) == 1 + 18 + 5 + 24 + 2

    assert client.delete(_url(engagement, pack.id), headers=HEADERS).status_code == 204

    assert _elements_of(engagement) == 0
    (event,) = _sql(
        "SELECT * FROM audit_events WHERE engagement_id = :e AND action = 'pack.removed'",
        e=engagement,
    )
    assert event["actor_id"] == "user-pack-owner"
    assert (event["artefact_type"], event["artefact_id"]) == (
        "engagement_pack",
        f"{engagement}.{pack.id}",
    )
    assert event["detail"] == {"packId": pack.id, "version": 1}
    again = client.delete(_url(engagement, pack.id), headers=HEADERS)
    assert again.status_code == 404

    assert _clone(client, engagement, pack.id).status_code == 201
    second = _cloned(client, engagement, pack.id)
    assert second["clonedAt"] > first["clonedAt"]
    assert second["components"] == first["components"]


def test_deleting_the_engagement_removes_its_clones(client: TestClient) -> None:
    engagement_id, other = _engagement(client), _engagement(client)
    pack = _mini()
    for each in (engagement_id, other):
        assert _clone(client, each, pack.id).status_code == 201
    kept = _elements_of(other)

    gone = client.delete(f"/api/v1/engagements/{engagement_id}", headers=HEADERS)

    assert gone.status_code == 204
    assert _elements_of(engagement_id) == 0
    assert _elements_of(other) == kept == 50


def test_cloning_and_removing_leave_a_span_each(
    client: TestClient, engagement: str
) -> None:
    pack = _mini()
    exporter = captured_spans()
    exporter.clear()

    for _ in range(2):
        _clone(client, engagement, pack.id)
    client.delete(_url(engagement, pack.id), headers=HEADERS)

    cloned, refused = spans_named(exporter, "agent.template.clone_pack")
    (removed,) = spans_named(exporter, "agent.template.remove_clone")
    for span in (cloned, refused, removed):
        assert span.attributes["agent.pack_id"] == pack.id
        assert span.attributes["agent.engagement_id"] == engagement
    assert cloned.attributes["agent.packs"] == 1
    assert cloned.attributes["agent.components"] == 18
    assert refused.attributes["agent.error"] == "PackRefused"
    assert "agent.error" not in removed.attributes


# ── at the same moment ───────────────────────────────────────────────────────


def test_of_two_clones_at_the_same_moment_one_is_refused(
    client: TestClient, engagement: str
) -> None:
    pack = _mini()

    def _first(session: Session) -> None:
        session.execute(
            text("SELECT 1 FROM engagements WHERE id = :e FOR UPDATE"),
            {"e": engagement},
        )
        session.execute(
            text(
                "INSERT INTO engagement_packs (id, engagement_id, pack_id, "
                "pack_version, name, layer, dependencies, cloned_by, "
                "cloned_by_name, cloned_at) VALUES "
                "(:id, :e, :p, 1, 'x', 'core', '[]', 'u', 'First', '2026-12-30T01')"
            ),
            {"id": f"{engagement}.{pack.id}", "e": engagement, "p": pack.id},
        )

    answer = _second_visit(_first, lambda: _clone(client, engagement, pack.id))

    assert answer.status_code == 409, answer.text
    assert answer.json()["detail"] == [
        f"{pack.id} version 1 is already cloned, by First on 2026-12-30"
    ]
    assert _elements_of(engagement) == 1


def test_a_pack_is_not_removed_while_a_clone_that_needs_it_is_written(
    client: TestClient, engagement: str
) -> None:
    entities, flows = _split()
    assert _clone(client, engagement, entities.id).status_code == 201

    def _cloning(session: Session) -> None:
        session.execute(
            text("SELECT 1 FROM engagements WHERE id = :e FOR UPDATE"),
            {"e": engagement},
        )
        engagement_pack_store.clone_pack(session, engagement, flows.id, ACTOR)

    answer = _second_visit(
        _cloning,
        lambda: client.delete(_url(engagement, entities.id), headers=HEADERS),
    )

    assert answer.status_code == 409, answer.text
    assert answer.json()["detail"] == [f"{flows.id} depends on it"]
    listed = client.get(_url(engagement), headers=HEADERS).json()
    assert {p["packId"] for p in listed} == {entities.id, flows.id}


@pytest.mark.parametrize("which", ["pack", "dependency"])
def test_a_pack_that_is_being_saved_is_copied_whole(
    client: TestClient, engagement: str, which: str
) -> None:
    entities, flows = _split()
    saved = flows if which == "pack" else entities
    renamed = [c.model_copy(update={"label": "Renamed"}) for c in saved.components]
    newer = saved.model_copy(update={"components": renamed})

    def _saving(session: Session) -> None:
        template_store._save(session, newer, ACTOR, 1)

    answer = _second_visit(_saving, lambda: _clone(client, engagement, flows.id))

    assert answer.status_code == 201, answer.text
    versions = {p["packId"]: p["packVersion"] for p in answer.json()}
    assert versions[saved.id] == 2
    labels = {c["label"] for c in _cloned(client, engagement, saved.id)["components"]}
    assert labels == {"Renamed"}
    _assert_faithful(engagement, saved.id)
