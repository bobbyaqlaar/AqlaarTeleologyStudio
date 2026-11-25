"""The evidence store end to end: upload, list, findings.

PB-096 slice 1. A refused file stores nothing, a snapshot is immutable, an
absent process is reported as nothing to compare rather than as every step
missing, and a snapshot dies with its engagement.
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
    "evidence_contract",
    "evidence_event_log",
    "evidence_conformance",
    "evidence_router",
    "engagements_router",
]

_LEAKED_MODULES = ("main", "agents_router", "initiative_draft")

CONSULTANT = "user-consultant"
STAKEHOLDER = "user-stakeholder"
OUTSIDER = "user-outsider"
STREAM = "o2c"

PROCESS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL">
  <bpmn:process id="Process_1" isExecutable="false">
    <bpmn:task id="Task_1" name="Receive order" />
    <bpmn:task id="Task_2" name="Check credit" />
    <bpmn:task id="Task_3" name="Ship goods" />
  </bpmn:process>
</bpmn:definitions>
"""

LOG = """case,activity,timestamp
ORD-1,Receive order,2026-11-01T09:00:00Z
ORD-1,Chase payment,2026-11-01T10:00:00Z
ORD-2,Receive order,2026-11-02T09:00:00Z
ORD-2,Check credit,2026-11-02T09:30:00Z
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
def evidence_api() -> Iterator[SimpleNamespace]:
    db_name = f"ots_evidence_{uuid.uuid4().hex[:8]}"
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
    app.include_router(imported["evidence_router"].router)
    app.include_router(imported["engagements_router"].router)
    client = TestClient(app)

    try:
        yield SimpleNamespace(
            client=client, db=imported["db"], db_models=imported["db_models"]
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


def _headers(user_id: str, role: str = "consultant") -> dict[str, str]:
    return {
        "X-OTS-User-Id": user_id,
        "X-OTS-User-Name": user_id,
        "X-OTS-User-Role": role,
    }


def _seed(api: SimpleNamespace, *, with_process: bool = True) -> str:
    engagement_id = f"eng-{uuid.uuid4().hex[:8]}"
    timestamp = api.db.now_iso()
    models = api.db_models
    with Session(api.db.engine) as session:
        session.add(
            models.EngagementRow(
                id=engagement_id,
                name="Evidence",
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
        session.commit()
    if with_process:
        with Session(api.db.engine) as session:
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
    return engagement_id


def _upload(api: SimpleNamespace, engagement_id: str, csv_text: str = LOG, **kwargs):
    return api.client.post(
        f"/api/v1/evidence/{engagement_id}/event-log",
        json={
            "streamType": kwargs.get("stream_type", STREAM),
            "filename": kwargs.get("filename", "acme-o2c.csv"),
            "csv": csv_text,
        },
        headers=_headers(
            kwargs.get("user", CONSULTANT), kwargs.get("role", "consultant")
        ),
    )


def test_an_upload_stores_a_snapshot_with_its_provenance(
    evidence_api: SimpleNamespace,
) -> None:
    api = evidence_api
    engagement_id = _seed(api)

    response = _upload(api, engagement_id)

    assert response.status_code == 200
    body = response.json()
    assert body["contractVersion"] == "1.0"
    assert body["sourceKind"] == "file"
    assert body["sourceSystem"] == "event_log_csv"
    assert body["sourceName"] == "acme-o2c.csv"
    assert body["extractedBy"] == CONSULTANT
    assert body["extractId"]
    assert body["extractedAt"]
    assert body["summary"] == {"cases": 2, "events": 4, "activities": 3}


def test_a_stored_snapshot_keeps_no_real_case_id(
    evidence_api: SimpleNamespace,
) -> None:
    api = evidence_api
    engagement_id = _seed(api)
    snapshot_id = _upload(api, engagement_id).json()["id"]

    with Session(api.db.engine) as session:
        rows = session.exec(
            select(api.db_models.EvidenceEventRow).where(
                api.db_models.EvidenceEventRow.snapshot_id == snapshot_id
            )
        ).all()

    assert rows
    assert {row.case_key for row in rows} == {"case-1", "case-2"}
    for row in rows:
        assert "ORD-" not in row.case_key


def test_a_refused_file_stores_nothing(evidence_api: SimpleNamespace) -> None:
    api = evidence_api
    engagement_id = _seed(api)

    response = _upload(api, engagement_id, "case,step,when\nA,Do it,now\n")

    assert response.status_code == 422
    assert "activity" in response.json()["detail"]
    listed = api.client.get(
        f"/api/v1/evidence/{engagement_id}", headers=_headers(CONSULTANT)
    )
    assert listed.json() == []


def test_a_half_readable_file_stores_nothing(evidence_api: SimpleNamespace) -> None:
    api = evidence_api
    engagement_id = _seed(api)

    response = _upload(
        api,
        engagement_id,
        "case,activity,timestamp\n"
        "A,Receive order,2026-11-01T09:00:00Z\n"
        "A,,2026-11-01T10:00:00Z\n",
    )

    assert response.status_code == 422
    assert "row 3" in response.json()["detail"]
    with Session(api.db.engine) as session:
        assert (
            session.exec(
                select(api.db_models.EvidenceSnapshotRow).where(
                    api.db_models.EvidenceSnapshotRow.engagement_id == engagement_id
                )
            ).all()
            == []
        )


def test_findings_name_what_the_log_confirms_and_what_neither_side_has(
    evidence_api: SimpleNamespace,
) -> None:
    api = evidence_api
    engagement_id = _seed(api)
    snapshot_id = _upload(api, engagement_id).json()["id"]

    body = api.client.get(
        f"/api/v1/evidence/{engagement_id}/{snapshot_id}/findings",
        headers=_headers(CONSULTANT),
    ).json()

    assert body["compared"] is True
    assert body["summary"] == {
        "confirms": 2,
        "missing_in_template": 1,
        "missing_in_system": 1,
    }
    by_type: dict[str, list[str]] = {}
    for finding in body["findings"]:
        by_type.setdefault(finding["findingType"], []).append(finding["subject"])
    assert sorted(by_type["confirms"]) == ["Check credit", "Receive order"]
    assert by_type["missing_in_template"] == ["Chase payment"]
    assert by_type["missing_in_system"] == ["Ship goods"]
    assert all(f["matcher"] == "exact" for f in body["findings"])


def test_no_process_is_nothing_to_compare_not_every_step_missing(
    evidence_api: SimpleNamespace,
) -> None:
    api = evidence_api
    engagement_id = _seed(api, with_process=False)
    snapshot_id = _upload(api, engagement_id).json()["id"]

    body = api.client.get(
        f"/api/v1/evidence/{engagement_id}/{snapshot_id}/findings",
        headers=_headers(CONSULTANT),
    ).json()

    assert body["compared"] is False
    assert body["findings"] == []
    assert body["summary"] == {}
    assert "nothing to compare" in body["reason"]


def test_a_stakeholder_cannot_upload_but_can_read(
    evidence_api: SimpleNamespace,
) -> None:
    api = evidence_api
    engagement_id = _seed(api)
    _upload(api, engagement_id)

    refused = _upload(api, engagement_id, user=STAKEHOLDER, role="stakeholder")
    listed = api.client.get(
        f"/api/v1/evidence/{engagement_id}",
        headers=_headers(STAKEHOLDER, "stakeholder"),
    )

    assert refused.status_code == 403
    assert listed.status_code == 200
    assert len(listed.json()) == 1


def test_a_non_member_cannot_see_the_evidence(evidence_api: SimpleNamespace) -> None:
    api = evidence_api
    engagement_id = _seed(api)
    _upload(api, engagement_id)

    listed = api.client.get(
        f"/api/v1/evidence/{engagement_id}", headers=_headers(OUTSIDER)
    )

    assert listed.status_code == 404


def test_another_engagements_snapshot_is_not_found_here(
    evidence_api: SimpleNamespace,
) -> None:
    api = evidence_api
    mine = _seed(api)
    theirs = _seed(api)
    snapshot_id = _upload(api, theirs).json()["id"]

    response = api.client.get(
        f"/api/v1/evidence/{mine}/{snapshot_id}/findings",
        headers=_headers(CONSULTANT),
    )

    assert response.status_code == 404


def test_a_re_upload_is_a_new_snapshot(evidence_api: SimpleNamespace) -> None:
    api = evidence_api
    engagement_id = _seed(api)

    first = _upload(api, engagement_id).json()
    second = _upload(api, engagement_id).json()

    assert first["id"] != second["id"]
    assert first["extractId"] != second["extractId"]
    listed = api.client.get(
        f"/api/v1/evidence/{engagement_id}", headers=_headers(CONSULTANT)
    ).json()
    assert len(listed) == 2


def test_an_upload_is_audited(evidence_api: SimpleNamespace) -> None:
    api = evidence_api
    engagement_id = _seed(api)
    snapshot_id = _upload(api, engagement_id).json()["id"]

    with Session(api.db.engine) as session:
        actions = {
            row.action: dict(row.detail or {})
            for row in session.exec(
                select(api.db_models.AuditEventRow).where(
                    api.db_models.AuditEventRow.engagement_id == engagement_id
                )
            ).all()
        }

    assert actions["evidence.uploaded"]["sourceName"] == "acme-o2c.csv"
    assert actions["evidence.uploaded"]["events"] == 4
    assert snapshot_id


def test_deleting_the_engagement_takes_its_evidence(
    evidence_api: SimpleNamespace,
) -> None:
    api = evidence_api
    engagement_id = _seed(api)
    snapshot_id = _upload(api, engagement_id).json()["id"]

    deleted = api.client.delete(
        f"/api/v1/engagements/{engagement_id}", headers=_headers(CONSULTANT)
    )

    assert deleted.status_code == 204
    with Session(api.db.engine) as session:
        assert session.get(api.db_models.EvidenceSnapshotRow, snapshot_id) is None
        assert (
            session.exec(
                select(api.db_models.EvidenceEventRow).where(
                    api.db_models.EvidenceEventRow.snapshot_id == snapshot_id
                )
            ).all()
            == []
        )


def test_an_unknown_stream_is_refused(evidence_api: SimpleNamespace) -> None:
    api = evidence_api
    engagement_id = _seed(api)

    response = _upload(api, engagement_id, stream_type="not-a-stream!!")

    assert response.status_code in (400, 422)
