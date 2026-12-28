"""A deleted engagement leaves nothing behind, and says so when it does.

PB-064 (R-18): delete cleared the five generic stream graphs only, so the
seeds graph and any custom stream's graph stayed in Fuseki; a failed clear
reached a log and nothing else; and `AgentScheduleRow` declared no `ondelete`
although its migration does, while delete never removed the rows itself.
"""

from __future__ import annotations

import importlib
import asyncio
import os
import sys
import uuid
from collections.abc import Iterator
from types import SimpleNamespace

import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg import sql
from sqlmodel import Session, SQLModel, select

from postgres_url import admin_url, app_url

MODULE_NAMES = [
    "auth",
    "db_models",
    "stream_ids",
    "function_units",
    "profiles",
    "models",
    "db",
    "audit",
    "membership",
    "scope",
    "org_themes",
    "agent_schedule",
    "fuseki_client",
    "fuseki_safe",
    "bpmn_utils",
    "engagements_router",
]

_LEAKED_MODULES = ("main", "agents_router", "initiative_draft")

CONSULTANT = "user-consultant"
CUSTOM_STREAM = "custom-field-ops"


def _clear_api_modules() -> None:
    for name in (*MODULE_NAMES, *_LEAKED_MODULES):
        sys.modules.pop(name, None)
        sys.modules.pop(f"services.api.{name}", None)
    SQLModel.metadata.clear()


def _drop_database(db_name: str) -> None:
    with psycopg.connect(admin_url(), autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT pg_terminate_backend(pid)
                FROM pg_stat_activity
                WHERE datname = %s AND pid <> pg_backend_pid()
                """,
                (db_name,),
            )
            cur.execute(
                sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(db_name))
            )


@pytest.fixture(scope="module")
def delete_api() -> Iterator[SimpleNamespace]:
    db_name = f"ots_eng_delete_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(admin_url(), autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db_name)))

    previous_db_url = os.environ.get("OTS_DATABASE_URL")
    previous_auth_mode = os.environ.get("OTS_AUTH_MODE")
    previous_oidc = os.environ.get("OTS_OIDC_ISSUER")
    os.environ["OTS_DATABASE_URL"] = app_url(db_name)
    os.environ["OTS_AUTH_MODE"] = "off"
    os.environ.pop("OTS_OIDC_ISSUER", None)

    _clear_api_modules()
    imported: dict[str, object] = {}
    for name in MODULE_NAMES:
        module = importlib.import_module(f"services.api.{name}")
        imported[name] = module
        sys.modules[name] = module
    imported["db"].init_db()

    app = FastAPI()
    app.include_router(imported["engagements_router"].router)
    client = TestClient(app)

    try:
        yield SimpleNamespace(
            client=client,
            db=imported["db"],
            db_models=imported["db_models"],
            router=imported["engagements_router"],
            fuseki_client=imported["fuseki_client"],
        )
    finally:
        client.close()
        _clear_api_modules()
        if previous_db_url is None:
            os.environ.pop("OTS_DATABASE_URL", None)
        else:
            os.environ["OTS_DATABASE_URL"] = previous_db_url
        if previous_auth_mode is None:
            os.environ.pop("OTS_AUTH_MODE", None)
        else:
            os.environ["OTS_AUTH_MODE"] = previous_auth_mode
        if previous_oidc is None:
            os.environ.pop("OTS_OIDC_ISSUER", None)
        else:
            os.environ["OTS_OIDC_ISSUER"] = previous_oidc
        _drop_database(db_name)


class FakeFuseki:
    """Records what delete asked to clear, and can refuse some of it."""

    def __init__(
        self, *, present: list[str] | None = None, fails: set[str] | None = None
    ):
        self.cleared: list[str] = []
        self.present = present if present is not None else []
        self.fails = fails or set()
        self.listed_for: list[str] = []

    def graph_uri(self, engagement_id: str, stream_type: str) -> str:
        return f"urn:ots:engagement:{engagement_id}:stream:{stream_type}"

    @staticmethod
    def seeds_graph_uri(engagement_id: str) -> str:
        return f"urn:ots:engagement:{engagement_id}:seeds"

    async def list_graph_uris(self) -> list[str]:
        return self.present

    async def engagement_graph_uris(self, engagement_id: str) -> list[str]:
        self.listed_for.append(engagement_id)
        prefix = f"urn:ots:engagement:{engagement_id}:"
        return [uri for uri in self.present if uri.startswith(prefix)]

    async def clear_graph(self, graph_uri: str) -> None:
        if graph_uri in self.fails:
            raise RuntimeError(f"fuseki refused {graph_uri}")
        self.cleared.append(graph_uri)


def _headers() -> dict[str, str]:
    return {
        "X-OTS-User-Id": CONSULTANT,
        "X-OTS-User-Name": CONSULTANT,
        "X-OTS-User-Role": "consultant",
    }


def _seed(api: SimpleNamespace, *, with_schedule: bool = True) -> str:
    """An engagement with one generic stream, one custom stream, a schedule."""
    engagement_id = f"eng-{uuid.uuid4().hex[:8]}"
    timestamp = api.db.now_iso()
    models = api.db_models
    with Session(api.db.engine) as session:
        session.add(
            models.EngagementRow(
                id=engagement_id,
                name="Delete me",
                client="Acme",
                industry="generic",
                status="draft",
                participants=[
                    {"userId": CONSULTANT, "role": "consultant", "functionUnits": []}
                ],
                function_units=["sales"],
                value_streams_config=[
                    {"type": "o2c", "label": "Order to Cash", "enabled": True},
                    {
                        "type": CUSTOM_STREAM,
                        "label": "Field ops",
                        "enabled": True,
                        "origin": "custom",
                    },
                ],
                created_at=timestamp,
                updated_at=timestamp,
            )
        )
        session.commit()

    # Children in a second transaction: a schedule row is only ever written for
    # an engagement that already exists.
    with Session(api.db.engine) as session:
        session.add(
            models.ValueStreamRow(
                id=f"stream-o2c-{uuid.uuid4().hex[:8]}",
                engagement_id=engagement_id,
                type="o2c",
                baseline_id="baseline-o2c",
                baseline_loaded=True,
            )
        )
        session.add(
            models.ValueStreamRow(
                id=f"stream-custom-{uuid.uuid4().hex[:8]}",
                engagement_id=engagement_id,
                type=CUSTOM_STREAM,
                baseline_id="baseline-custom",
                baseline_loaded=True,
            )
        )
        if with_schedule:
            session.add(
                models.AgentScheduleRow(
                    id=f"sched-{uuid.uuid4().hex[:8]}",
                    engagement_id=engagement_id,
                    stream_type="o2c",
                    job_type="industry_standards",
                    enabled=True,
                )
            )
        session.commit()
    return engagement_id


def _delete(api: SimpleNamespace, engagement_id: str):
    return api.client.delete(f"/api/v1/engagements/{engagement_id}", headers=_headers())


def _audit_actions(api: SimpleNamespace, engagement_id: str) -> dict[str, dict]:
    with Session(api.db.engine) as session:
        rows = session.exec(
            select(api.db_models.AuditEventRow).where(
                api.db_models.AuditEventRow.engagement_id == engagement_id
            )
        ).all()
        return {row.action: dict(row.detail or {}) for row in rows}


def test_delete_clears_the_seeds_graph(
    delete_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = delete_api
    engagement_id = _seed(api)
    fake = FakeFuseki()
    monkeypatch.setattr(api.router, "fuseki", fake)

    assert _delete(api, engagement_id).status_code == 204
    assert f"urn:ots:engagement:{engagement_id}:seeds" in fake.cleared


def test_delete_clears_a_custom_streams_graph(
    delete_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = delete_api
    engagement_id = _seed(api)
    fake = FakeFuseki()
    monkeypatch.setattr(api.router, "fuseki", fake)

    _delete(api, engagement_id)

    assert f"urn:ots:engagement:{engagement_id}:stream:{CUSTOM_STREAM}" in fake.cleared
    assert f"urn:ots:engagement:{engagement_id}:stream:o2c" in fake.cleared


def test_delete_clears_a_graph_only_the_store_knows_about(
    delete_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = delete_api
    engagement_id = _seed(api)
    orphan = f"urn:ots:engagement:{engagement_id}:stream:stream-nobody-recorded"
    fake = FakeFuseki(present=[orphan])
    monkeypatch.setattr(api.router, "fuseki", fake)

    _delete(api, engagement_id)

    assert orphan in fake.cleared


def test_delete_leaves_another_engagements_graphs_alone(
    delete_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = delete_api
    engagement_id = _seed(api)
    neighbour = f"urn:ots:engagement:{engagement_id}0:stream:o2c"
    fake = FakeFuseki(present=[neighbour])
    monkeypatch.setattr(api.router, "fuseki", fake)

    _delete(api, engagement_id)

    assert neighbour not in fake.cleared


def test_a_graph_that_could_not_be_cleared_is_named_in_the_audit_trail(
    delete_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = delete_api
    engagement_id = _seed(api)
    stuck = f"urn:ots:engagement:{engagement_id}:seeds"
    fake = FakeFuseki(fails={stuck})
    monkeypatch.setattr(api.router, "fuseki", fake)

    response = _delete(api, engagement_id)

    assert response.status_code == 204
    actions = _audit_actions(api, engagement_id)
    assert "engagement.deleted" in actions
    assert stuck in actions["engagement.graphs_not_cleared"]["graphs"]
    with Session(api.db.engine) as session:
        assert session.get(api.db_models.EngagementRow, engagement_id) is None


def test_startup_finishes_a_delete_the_store_missed(
    delete_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """PB-155: graphs are stored, so a restart no longer removes them."""
    api = delete_api
    gone, kept, unrecorded = _seed(api), _seed(api), f"eng-{uuid.uuid4().hex[:8]}"
    seeds = {eng: f"urn:ots:engagement:{eng}:seeds" for eng in (gone, kept, unrecorded)}
    neighbour = f"urn:ots:engagement:{gone}0:seeds"
    monkeypatch.setattr(api.router, "fuseki", FakeFuseki(fails={seeds[gone]}))
    _delete(api, gone)
    # `kept` was deleted and is back, as after a restored database. The other has
    # no row and no recorded delete, as in somebody else's database.
    with Session(api.db.engine) as session:
        for engagement_id, action in (
            (kept, "engagement.deleted"),
            (unrecorded, "engagement.created"),
        ):
            session.add(
                api.db_models.AuditEventRow(
                    actor_id="x",
                    actor_name="x",
                    action=action,
                    artefact_type="engagement",
                    artefact_id=engagement_id,
                    engagement_id=engagement_id,
                    created_at=api.db.now_iso(),
                )
            )
        session.commit()

    back = FakeFuseki(present=[*seeds.values(), neighbour, "urn:ots:thesaurus:dc"])
    monkeypatch.setattr(api.router, "fuseki", back)

    assert asyncio.run(api.router.clear_graphs_left_behind()) == [seeds[gone]]
    assert back.cleared == [seeds[gone]]


def test_a_store_that_could_not_be_listed_is_not_reported_as_clean(
    delete_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = delete_api
    engagement_id = _seed(api)

    class Unlistable(FakeFuseki):
        async def engagement_graph_uris(self, engagement_id: str) -> list[str]:
            raise RuntimeError("fuseki down")

    fake = Unlistable()
    monkeypatch.setattr(api.router, "fuseki", fake)

    assert _delete(api, engagement_id).status_code == 204

    detail = _audit_actions(api, engagement_id)["engagement.graphs_not_cleared"]
    assert detail["listed"] is False
    assert detail["graphs"] == []
    # The names it did know were still cleared.
    assert f"urn:ots:engagement:{engagement_id}:seeds" in fake.cleared


def test_a_graph_in_both_the_known_set_and_the_listing_is_reported_once(
    delete_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = delete_api
    engagement_id = _seed(api)
    stuck = f"urn:ots:engagement:{engagement_id}:seeds"
    # The store still reports it, because clearing it failed.
    fake = FakeFuseki(present=[stuck], fails={stuck})
    monkeypatch.setattr(api.router, "fuseki", fake)

    _delete(api, engagement_id)

    graphs = _audit_actions(api, engagement_id)["engagement.graphs_not_cleared"][
        "graphs"
    ]
    assert graphs.count(stuck) == 1


def test_a_clean_delete_records_no_leftover_event(
    delete_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = delete_api
    engagement_id = _seed(api)
    monkeypatch.setattr(api.router, "fuseki", FakeFuseki())

    _delete(api, engagement_id)

    assert "engagement.graphs_not_cleared" not in _audit_actions(api, engagement_id)


def test_delete_removes_the_engagements_schedule_rows(
    delete_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = delete_api
    engagement_id = _seed(api)
    monkeypatch.setattr(api.router, "fuseki", FakeFuseki())

    assert _delete(api, engagement_id).status_code == 204

    with Session(api.db.engine) as session:
        rows = session.exec(
            select(api.db_models.AgentScheduleRow).where(
                api.db_models.AgentScheduleRow.engagement_id == engagement_id
            )
        ).all()
    assert rows == []


def test_the_schedule_model_declares_the_cascade_its_migration_declares(
    delete_api: SimpleNamespace,
) -> None:
    """`create_all` must build the constraint `e1a2b3c4d5f6` builds."""
    table = delete_api.db_models.AgentScheduleRow.__table__
    engagement_fks = [
        fk for fk in table.foreign_keys if fk.column.table.name == "engagements"
    ]

    assert engagement_fks, "agent_schedules has no foreign key to engagements"
    assert [fk.ondelete for fk in engagement_fks] == ["CASCADE"]


def test_a_graph_prefix_does_not_match_a_longer_engagement_id(
    delete_api: SimpleNamespace,
) -> None:
    is_engagement_graph = delete_api.fuseki_client.is_engagement_graph

    assert is_engagement_graph("urn:ots:engagement:eng-1:seeds", "eng-1") is True
    assert is_engagement_graph("urn:ots:engagement:eng-1:stream:o2c", "eng-1") is True
    assert is_engagement_graph("urn:ots:engagement:eng-10:stream:o2c", "eng-1") is False
    assert is_engagement_graph("urn:ots:engagement:eng-1", "eng-1") is False
    assert is_engagement_graph("urn:ots:thesaurus:apqc", "eng-1") is False
    assert is_engagement_graph("", "eng-1") is False
