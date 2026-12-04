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
    "evidence_contract",
    "evidence_api_extract",
    "evidence_store",
    "evidence_salesforce",
    "evidence_jira",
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
            contract=imported["evidence_contract"],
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


def _extractor(api: SimpleNamespace, value: str | None):
    """A fake Salesforce extract: one discovered field, with this value."""
    contract = api.contract
    object_name, _, field_name = MAPPED_FIELD.partition(".")

    async def extract(instance_url: str, *, extracted_by: str, **kwargs):
        return contract.EvidenceDocument(
            source_kind="api",
            source_system="salesforce",
            source_name=instance_url,
            extract_id="extract-test",
            extracted_at="2026-12-01T09:00:00+00:00",
            extracted_by=extracted_by,
            schema_fields=[
                contract.EvidenceSchemaField(
                    object_name=object_name,
                    field_name=field_name,
                    data_type="picklist",
                    example_value=value,
                )
            ],
        )

    return extract


def _use_extractor(api, monkeypatch, value: str | None) -> None:
    monkeypatch.setitem(api.router.EXTRACTORS, "salesforce", _extractor(api, value))


def _preview(api: SimpleNamespace, engagement_id: str):
    """Preview extracts and stores; its snapshot id is what apply quotes."""
    return api.client.post(
        f"/api/v1/connectors/{engagement_id}/salesforce/preview",
        json={"streamType": STREAM},
        headers=_headers(CONSULTANT, "consultant"),
    )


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


def test_apply_ignores_a_crafted_payload_and_writes_what_the_extract_held(
    connector_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The PB-084 property, now against stored evidence."""
    api = connector_api
    engagement_id = _seed(api)
    _use_extractor(api, monkeypatch, "Closed Won")
    snapshot_id = _preview(api, engagement_id).json()["snapshotId"]

    crafted = _crafted_payload()
    crafted["snapshotId"] = snapshot_id
    response = api.client.post(
        f"/api/v1/connectors/{engagement_id}/salesforce/apply",
        json=crafted,
        headers=_headers(CONSULTANT, "consultant"),
    )

    assert response.status_code == 200
    written = _element_meta(api, engagement_id)["Task_1"]["connectorData"]
    assert written == {MAPPED_FIELD: "Closed Won"}
    assert "injected" not in written
    assert "pwned" not in written.values()


def test_preview_stores_one_snapshot_that_apply_then_reads(
    connector_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = connector_api
    engagement_id = _seed(api)
    _use_extractor(api, monkeypatch, "Closed Won")

    preview = _preview(api, engagement_id).json()

    assert preview["snapshotId"]
    assert preview["summary"]["ready"] == 1
    with Session(api.db.engine) as session:
        snapshot = session.get(api.db_models.EvidenceSnapshotRow, preview["snapshotId"])
    assert snapshot.source_kind == "api"
    assert snapshot.source_system == "salesforce"
    assert snapshot.extracted_by == CONSULTANT


def test_apply_calls_no_system(
    connector_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The double live call PB-084 had to accept is gone."""
    api = connector_api
    engagement_id = _seed(api)
    calls: list[str] = []

    async def counting_extract(instance_url: str, *, extracted_by: str, **kwargs):
        calls.append(instance_url)
        return await _extractor(api, "Closed Won")(
            instance_url, extracted_by=extracted_by
        )

    monkeypatch.setitem(api.router.EXTRACTORS, "salesforce", counting_extract)
    snapshot_id = _preview(api, engagement_id).json()["snapshotId"]
    assert len(calls) == 1

    api.client.post(
        f"/api/v1/connectors/{engagement_id}/salesforce/apply",
        json={"streamType": STREAM, "snapshotId": snapshot_id},
        headers=_headers(CONSULTANT, "consultant"),
    )

    assert len(calls) == 1


def test_apply_writes_the_extract_it_was_given_not_the_newest(
    connector_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A value that changed after the preview does not land instead."""
    api = connector_api
    engagement_id = _seed(api)
    _use_extractor(api, monkeypatch, "Closed Won")
    first = _preview(api, engagement_id).json()["snapshotId"]
    _use_extractor(api, monkeypatch, "Changed Since")
    _preview(api, engagement_id)

    api.client.post(
        f"/api/v1/connectors/{engagement_id}/salesforce/apply",
        json={"streamType": STREAM, "snapshotId": first},
        headers=_headers(CONSULTANT, "consultant"),
    )

    written = _element_meta(api, engagement_id)["Task_1"]["connectorData"]
    assert written == {MAPPED_FIELD: "Closed Won"}


def test_apply_with_no_extract_refuses_instead_of_calling_the_system(
    connector_api: SimpleNamespace,
) -> None:
    api = connector_api
    engagement_id = _seed(api)

    body = api.client.post(
        f"/api/v1/connectors/{engagement_id}/salesforce/apply",
        json={"streamType": STREAM},
        headers=_headers(CONSULTANT, "consultant"),
    ).json()

    assert body["applied"] == 0
    assert "Run preview first" in body["message"]
    assert _element_meta(api, engagement_id) == {}


def test_a_snapshot_from_another_connector_is_refused(
    connector_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = connector_api
    engagement_id = _seed(api)
    _use_extractor(api, monkeypatch, "Closed Won")
    snapshot_id = _preview(api, engagement_id).json()["snapshotId"]

    response = api.client.post(
        f"/api/v1/connectors/{engagement_id}/jira/apply",
        json={"streamType": STREAM, "snapshotId": snapshot_id},
        headers=_headers(CONSULTANT, "consultant"),
    )

    assert response.status_code == 404
    assert _element_meta(api, engagement_id) == {}


def test_a_snapshot_from_another_engagement_is_refused(
    connector_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = connector_api
    mine = _seed(api)
    theirs = _seed(api)
    _use_extractor(api, monkeypatch, "Closed Won")
    theirs_snapshot = _preview(api, theirs).json()["snapshotId"]

    response = api.client.post(
        f"/api/v1/connectors/{mine}/salesforce/apply",
        json={"streamType": STREAM, "snapshotId": theirs_snapshot},
        headers=_headers(CONSULTANT, "consultant"),
    )

    assert response.status_code == 404
    assert _element_meta(api, mine) == {}


def test_apply_writes_nothing_when_no_mapping_backs_it(
    connector_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = connector_api
    engagement_id = _seed(api)
    _use_extractor(api, monkeypatch, "Closed Won")
    snapshot_id = _preview(api, engagement_id).json()["snapshotId"]
    with Session(api.db.engine) as session:
        session.exec(
            delete(api.db_models.ConnectorMappingRow).where(
                api.db_models.ConnectorMappingRow.engagement_id == engagement_id
            )
        )
        session.commit()

    crafted = _crafted_payload()
    crafted["snapshotId"] = snapshot_id
    response = api.client.post(
        f"/api/v1/connectors/{engagement_id}/salesforce/apply",
        json=crafted,
        headers=_headers(CONSULTANT, "consultant"),
    )

    assert response.status_code == 200
    assert response.json()["applied"] == 0
    assert _element_meta(api, engagement_id) == {}


def test_apply_refuses_when_the_connector_is_not_connected(
    connector_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Disconnect still stops an import, even though apply reads stored rows."""
    api = connector_api
    engagement_id = _seed(api, connected=False)
    _use_extractor(api, monkeypatch, "Closed Won")

    body = api.client.post(
        f"/api/v1/connectors/{engagement_id}/salesforce/apply",
        json={"streamType": STREAM},
        headers=_headers(CONSULTANT, "consultant"),
    ).json()

    assert body["applied"] == 0
    assert "Connect" in body["message"]
    assert _element_meta(api, engagement_id) == {}


def test_an_unreachable_system_stores_no_snapshot_and_writes_nothing(
    connector_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = connector_api
    engagement_id = _seed(api)

    async def boom(instance_url: str, *, extracted_by: str, **kwargs):
        raise api.clients.ConnectorError("Salesforce unreachable")

    monkeypatch.setitem(api.router.EXTRACTORS, "salesforce", boom)

    preview = _preview(api, engagement_id).json()
    apply_body = api.client.post(
        f"/api/v1/connectors/{engagement_id}/salesforce/apply",
        json={"streamType": STREAM},
        headers=_headers(CONSULTANT, "consultant"),
    ).json()

    assert "no merge" in preview["error"].lower()
    assert preview["snapshotId"] is None
    with Session(api.db.engine) as session:
        assert (
            session.exec(
                select(api.db_models.EvidenceSnapshotRow).where(
                    api.db_models.EvidenceSnapshotRow.engagement_id == engagement_id
                )
            ).all()
            == []
        )
    assert apply_body["applied"] == 0
    assert _element_meta(api, engagement_id) == {}


def test_a_field_absent_from_the_schema_is_not_written(
    connector_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ "Not in the schema" and "no value in this extract" are different."""
    api = connector_api
    engagement_id = _seed(api)
    contract = api.contract

    async def other_field_only(instance_url: str, *, extracted_by: str, **kwargs):
        return contract.EvidenceDocument(
            source_kind="api",
            source_system="salesforce",
            source_name=instance_url,
            extract_id="extract-test",
            extracted_at="2026-12-01T09:00:00+00:00",
            extracted_by=extracted_by,
            schema_fields=[
                contract.EvidenceSchemaField(
                    object_name="Opportunity",
                    field_name="Amount",
                    example_value="1200",
                )
            ],
        )

    monkeypatch.setitem(api.router.EXTRACTORS, "salesforce", other_field_only)
    preview = _preview(api, engagement_id).json()

    assert preview["summary"]["unmapped"] == 1
    assert "not in the system's schema" in preview["items"][0]["note"]
    api.client.post(
        f"/api/v1/connectors/{engagement_id}/salesforce/apply",
        json={"streamType": STREAM, "snapshotId": preview["snapshotId"]},
        headers=_headers(CONSULTANT, "consultant"),
    )
    assert _element_meta(api, engagement_id) == {}


def test_a_discovered_field_with_no_value_says_so(
    connector_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = connector_api
    engagement_id = _seed(api)
    _use_extractor(api, monkeypatch, None)

    preview = _preview(api, engagement_id).json()

    assert preview["summary"]["unmapped"] == 1
    assert "carried no value" in preview["items"][0]["note"]


def test_apply_without_a_snapshot_id_uses_the_newest_extract(
    connector_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An older client posts no id and still gets a correct answer."""
    api = connector_api
    engagement_id = _seed(api)
    _use_extractor(api, monkeypatch, "Closed Won")
    _preview(api, engagement_id)

    response = api.client.post(
        f"/api/v1/connectors/{engagement_id}/salesforce/apply",
        json={"streamType": STREAM},
        headers=_headers(CONSULTANT, "consultant"),
    )

    assert response.json()["applied"] == 1
    assert _element_meta(api, engagement_id)["Task_1"]["connectorData"] == {
        MAPPED_FIELD: "Closed Won"
    }


def test_a_mapping_whose_step_is_gone_is_not_written(
    connector_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = connector_api
    engagement_id = _seed(api)
    _use_extractor(api, monkeypatch, "Closed Won")
    snapshot_id = _preview(api, engagement_id).json()["snapshotId"]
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
        json={"streamType": STREAM, "snapshotId": snapshot_id},
        headers=_headers(CONSULTANT, "consultant"),
    )

    assert response.json()["applied"] == 0
    assert _element_meta(api, engagement_id) == {}
