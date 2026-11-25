"""A connector write is what the server derived, not what the browser posted.

PB-084 (D-16): apply wrote the client's `source_value` under the client's
`source_field`, the four write paths had no role gate, and SOQL was built by
interpolating mapping strings.
"""

from __future__ import annotations

import importlib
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
from sqlmodel import Session, SQLModel, delete, select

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
    "process_targets",
    "connector_clients",
    "connectors_router",
]

_LEAKED_MODULES = ("main", "agents_router", "initiative_draft")

CONSULTANT = "user-consultant"
STAKEHOLDER = "user-stakeholder"
STREAM = "o2c"
MAPPED_FIELD = "Opportunity.StageName"

PROCESS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL">
  <bpmn:process id="Process_1" isExecutable="false">
    <bpmn:task id="Task_1" name="Capture order" />
    <bpmn:task id="Task_2" name="Approve order" />
  </bpmn:process>
</bpmn:definitions>
"""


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
def connector_api() -> Iterator[SimpleNamespace]:
    db_name = f"ots_conn_gate_{uuid.uuid4().hex[:8]}"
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
    app.include_router(imported["connectors_router"].router)
    client = TestClient(app)

    try:
        yield SimpleNamespace(
            client=client,
            db=imported["db"],
            db_models=imported["db_models"],
            router=imported["connectors_router"],
            clients=imported["connector_clients"],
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


def _headers(user_id: str, role: str) -> dict[str, str]:
    return {
        "X-OTS-User-Id": user_id,
        "X-OTS-User-Name": user_id,
        "X-OTS-User-Role": role,
    }


def _seed(api: SimpleNamespace, *, connected: bool = True) -> str:
    """An engagement both actors belong to, with a process and one mapping."""
    engagement_id = f"eng-{uuid.uuid4().hex[:8]}"
    timestamp = api.db.now_iso()
    models = api.db_models
    with Session(api.db.engine) as session:
        session.add(
            models.EngagementRow(
                id=engagement_id,
                name="Connector gate",
                client="Acme",
                industry="generic",
                status="draft",
                participants=[
                    {"userId": CONSULTANT, "role": "consultant", "functionUnits": []},
                    {"userId": STAKEHOLDER, "role": "stakeholder", "functionUnits": []},
                ],
                function_units=["sales"],
                value_streams_config=[
                    {"type": STREAM, "label": "Order to Cash", "enabled": True}
                ],
                created_at=timestamp,
                updated_at=timestamp,
            )
        )
        session.add(
            models.ProcessStateRow(
                engagement_id=engagement_id,
                stream_type=STREAM,
                bpmn_xml=PROCESS_XML,
                element_meta={},
                updated_at=timestamp,
            )
        )
        session.commit()

    # Seed the connector rows, then make them usable for a write.
    with Session(api.db.engine) as session:
        api.router._ensure_state(session, engagement_id)
    with Session(api.db.engine) as session:
        session.exec(
            delete(models.ConnectorMappingRow).where(
                models.ConnectorMappingRow.engagement_id == engagement_id
            )
        )
        session.add(
            models.ConnectorMappingRow(
                id=f"map-{uuid.uuid4().hex[:8]}",
                engagement_id=engagement_id,
                connector_type="salesforce",
                source_field=MAPPED_FIELD,
                target_field="Task_1",
                target_type="bpmn_task",
                target_label="Capture order",
                stream_type=STREAM,
            )
        )
        for row in session.exec(
            select(models.ConnectorConnectionRow).where(
                models.ConnectorConnectionRow.engagement_id == engagement_id
            )
        ).all():
            row.connected = connected
            session.add(row)
        session.commit()
    return engagement_id


def _element_meta(api: SimpleNamespace, engagement_id: str) -> dict:
    with Session(api.db.engine) as session:
        state = session.get(api.db_models.ProcessStateRow, (engagement_id, STREAM))
        return dict(state.element_meta or {})


def _sampler(value: str | None):
    async def sample(instance_url: str, source_fields: list[str]) -> dict:
        return {field: value for field in source_fields}

    return sample


def _crafted_payload() -> dict:
    """What a browser could post: a ready item the server never derived."""
    return {
        "streamType": STREAM,
        "preview": {
            "connectorType": "salesforce",
            "streamType": STREAM,
            "items": [
                {
                    "id": "preview-crafted",
                    "sourceField": "injected",
                    "sourceValue": "pwned",
                    "targetField": "Task_1",
                    "targetLabel": "Capture order",
                    "targetType": "bpmn_task",
                    "streamType": STREAM,
                    "status": "ready",
                    "note": None,
                }
            ],
            "summary": {"ready": 1, "conflict": 0, "unmapped": 0},
            "error": None,
        },
    }


def test_a_stakeholder_cannot_run_a_connector_write(
    connector_api: SimpleNamespace,
) -> None:
    api = connector_api
    engagement_id = _seed(api)
    headers = _headers(STAKEHOLDER, "stakeholder")
    base = f"/api/v1/connectors/{engagement_id}/salesforce"

    calls = [
        api.client.post(
            f"{base}/connect",
            json={"instanceUrl": "https://x.example"},
            headers=headers,
        ),
        api.client.post(f"{base}/disconnect", headers=headers),
        api.client.post(
            f"{base}/preview", json={"streamType": STREAM}, headers=headers
        ),
        api.client.post(f"{base}/apply", json=_crafted_payload(), headers=headers),
    ]

    assert [response.status_code for response in calls] == [403, 403, 403, 403]
    assert _element_meta(api, engagement_id) == {}


def test_a_stakeholder_may_still_read_the_connector_list(
    connector_api: SimpleNamespace,
) -> None:
    api = connector_api
    engagement_id = _seed(api)
    headers = _headers(STAKEHOLDER, "stakeholder")

    listed = api.client.get(f"/api/v1/connectors/{engagement_id}", headers=headers)
    mappings = api.client.get(
        f"/api/v1/connectors/{engagement_id}/mappings", headers=headers
    )

    assert listed.status_code == 200
    assert mappings.status_code == 200


def test_apply_ignores_a_crafted_payload_and_writes_what_it_derived(
    connector_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = connector_api
    engagement_id = _seed(api)
    monkeypatch.setitem(api.clients.SAMPLERS, "salesforce", _sampler("Closed Won"))

    response = api.client.post(
        f"/api/v1/connectors/{engagement_id}/salesforce/apply",
        json=_crafted_payload(),
        headers=_headers(CONSULTANT, "consultant"),
    )

    assert response.status_code == 200
    written = _element_meta(api, engagement_id)["Task_1"]["connectorData"]
    assert written == {MAPPED_FIELD: "Closed Won"}
    assert "injected" not in written
    assert "pwned" not in written.values()


def test_apply_writes_nothing_when_no_mapping_backs_it(
    connector_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = connector_api
    engagement_id = _seed(api)
    monkeypatch.setitem(api.clients.SAMPLERS, "salesforce", _sampler("Closed Won"))
    with Session(api.db.engine) as session:
        session.exec(
            delete(api.db_models.ConnectorMappingRow).where(
                api.db_models.ConnectorMappingRow.engagement_id == engagement_id
            )
        )
        session.commit()

    response = api.client.post(
        f"/api/v1/connectors/{engagement_id}/salesforce/apply",
        json=_crafted_payload(),
        headers=_headers(CONSULTANT, "consultant"),
    )

    assert response.status_code == 200
    assert response.json()["applied"] == 0
    assert _element_meta(api, engagement_id) == {}


def test_apply_refuses_when_the_connector_is_not_connected(
    connector_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = connector_api
    engagement_id = _seed(api, connected=False)
    monkeypatch.setitem(api.clients.SAMPLERS, "salesforce", _sampler("Closed Won"))

    response = api.client.post(
        f"/api/v1/connectors/{engagement_id}/salesforce/apply",
        json={"streamType": STREAM},
        headers=_headers(CONSULTANT, "consultant"),
    )

    body = response.json()
    assert response.status_code == 200
    assert body["applied"] == 0
    assert "Connect" in body["message"]
    assert _element_meta(api, engagement_id) == {}


def test_apply_writes_nothing_when_the_system_cannot_be_reached(
    connector_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = connector_api
    engagement_id = _seed(api)

    async def boom(instance_url: str, source_fields: list[str]) -> dict:
        raise api.clients.ConnectorError("Salesforce unreachable")

    monkeypatch.setitem(api.clients.SAMPLERS, "salesforce", boom)

    response = api.client.post(
        f"/api/v1/connectors/{engagement_id}/salesforce/apply",
        json={"streamType": STREAM},
        headers=_headers(CONSULTANT, "consultant"),
    )

    body = response.json()
    assert response.status_code == 200
    assert body["applied"] == 0
    assert "no merge" in body["message"].lower()
    assert _element_meta(api, engagement_id) == {}


def test_apply_without_a_posted_preview_still_works(
    connector_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = connector_api
    engagement_id = _seed(api)
    monkeypatch.setitem(api.clients.SAMPLERS, "salesforce", _sampler("Closed Won"))

    response = api.client.post(
        f"/api/v1/connectors/{engagement_id}/salesforce/apply",
        json={"streamType": STREAM},
        headers=_headers(CONSULTANT, "consultant"),
    )

    assert response.status_code == 200
    assert response.json()["applied"] == 1
    assert _element_meta(api, engagement_id)["Task_1"]["connectorData"] == {
        MAPPED_FIELD: "Closed Won"
    }


def test_a_mapping_whose_step_is_gone_is_not_written(
    connector_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = connector_api
    engagement_id = _seed(api)
    monkeypatch.setitem(api.clients.SAMPLERS, "salesforce", _sampler("Closed Won"))
    with Session(api.db.engine) as session:
        mapping = session.exec(
            select(api.db_models.ConnectorMappingRow).where(
                api.db_models.ConnectorMappingRow.engagement_id == engagement_id
            )
        ).one()
        mapping.target_field = "Task_does_not_exist"
        session.add(mapping)
        session.commit()

    response = api.client.post(
        f"/api/v1/connectors/{engagement_id}/salesforce/apply",
        json={"streamType": STREAM},
        headers=_headers(CONSULTANT, "consultant"),
    )

    assert response.json()["applied"] == 0
    assert _element_meta(api, engagement_id) == {}


def test_a_soql_identifier_must_be_an_identifier(
    connector_api: SimpleNamespace,
) -> None:
    is_identifier = connector_api.clients._is_sf_identifier

    assert is_identifier("Opportunity") is True
    assert is_identifier("StageName") is True
    assert is_identifier("Custom_Field__c") is True

    assert is_identifier("") is False
    assert is_identifier("  ") is False
    assert is_identifier("1Opportunity") is False
    assert is_identifier("Name FROM User") is False
    assert is_identifier("Name, Id") is False
    assert is_identifier("Id WHERE Id != null") is False
    assert is_identifier("Id) OR (1=1") is False
    assert is_identifier("Id'--") is False
    assert is_identifier("a" * 81) is False
