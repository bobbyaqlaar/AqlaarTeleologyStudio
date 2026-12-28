"""A pack clone refuses unpublished packs and does not copy a clear one."""

from __future__ import annotations

import importlib
import os
import sys
import uuid
from types import SimpleNamespace

import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg import sql
from sqlmodel import SQLModel

from postgres_url import admin_url, app_url
from services.templates.model import Pack
from services.templates.pack_file import PackFileError, pack_from_dict, pack_to_dict
from services.templates.publish_gate import (
    DRAFT,
    LICENCE,
    MAPPING,
    CloneNotBuilt,
    PackNotPublishable,
    clone_pack_into_engagement,
    publish_refusals,
)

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
    "template_store",
    "engagements_router",
]

_LEAKED_MODULES = ("main", "agents_router", "initiative_draft")

LICENCE_NOTE = "verify before publishing; this note is not a recorded check"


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


def _pack(**overrides: object) -> Pack:
    fields: dict[str, object] = {
        "id": "pack-1",
        "name": "Pack",
        "layer": "industry",
        "licence": LICENCE_NOTE,
    }
    fields.update(overrides)
    return Pack(**fields)  # type: ignore[arg-type]


def test_a_licence_note_is_not_a_recorded_verification() -> None:
    reasons = publish_refusals(_pack(status="published", mapping_draft=False))
    assert reasons == [LICENCE]


def test_each_fact_refuses_on_its_own() -> None:
    verified = "2026-11-24T00:00:00+00:00"
    assert publish_refusals(
        _pack(status="draft", licence_verified_at=verified, mapping_draft=False)
    ) == [DRAFT]
    assert publish_refusals(
        _pack(status="published", licence_verified_at="  ", mapping_draft=False)
    ) == [LICENCE]
    assert publish_refusals(
        _pack(status="published", licence_verified_at=verified, mapping_draft=True)
    ) == [MAPPING]


def test_a_draft_pack_reports_every_reason() -> None:
    reasons = publish_refusals(
        _pack(status="draft", licence_verified_at=None, mapping_draft=True)
    )
    assert reasons == [DRAFT, LICENCE, MAPPING]
    with pytest.raises(PackNotPublishable) as refused:
        clone_pack_into_engagement(
            _pack(status="draft", licence_verified_at=None, mapping_draft=True)
        )
    assert refused.value.reasons == [DRAFT, LICENCE, MAPPING]


def test_a_clear_pack_is_not_copied() -> None:
    pack = _pack(
        status="published",
        licence_verified_at="2026-11-24T00:00:00+00:00",
        mapping_draft=False,
    )
    with pytest.raises(CloneNotBuilt) as pending:
        clone_pack_into_engagement(pack)
    assert pending.value.pack_id == pack.id
    assert pack.status == "published"


def test_pack_file_round_trips_the_new_facts_and_rejects_a_string_bool() -> None:
    stored = pack_to_dict(_pack(licence_verified_at=None, mapping_draft=False))
    assert "licenceVerifiedAt" not in stored
    assert "mappingDraft" not in stored
    again = pack_from_dict(stored)
    assert again.licence_verified_at is None
    assert again.mapping_draft is False

    marked = pack_from_dict(
        {
            "id": "pack-1",
            "name": "Pack",
            "layer": "industry",
            "mappingDraft": True,
            "licenceVerifiedAt": "2026-11-24T00:00:00+00:00",
        }
    )
    assert marked.mapping_draft is True
    assert marked.licence_verified_at == "2026-11-24T00:00:00+00:00"
    written = pack_to_dict(marked)
    assert written["mappingDraft"] is True
    assert pack_from_dict(written).mapping_draft is True

    with pytest.raises(PackFileError):
        pack_from_dict(
            {
                "id": "pack-1",
                "name": "Pack",
                "layer": "industry",
                "mappingDraft": "false",
            }
        )


@pytest.fixture(scope="module")
def clone_api() -> SimpleNamespace:
    db_name = f"ots_pack_{uuid.uuid4().hex[:8]}"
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
            client=client, db=imported["db"], models=imported["db_models"]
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


def _store_pack(clone_api: SimpleNamespace, **overrides: object) -> str:
    pack_id = str(overrides.pop("id", f"pack-{uuid.uuid4().hex[:8]}"))
    fields: dict[str, object] = {
        "id": pack_id,
        "name": "Pack",
        "layer": "industry",
        "version": 1,
        "status": "draft",
        "licence": LICENCE_NOTE,
        "licence_verified_at": None,
        "mapping_draft": True,
        "content_hash": uuid.uuid4().hex,
        "created_at": "2026-11-24T00:00:00+00:00",
        "updated_at": "2026-11-24T00:00:00+00:00",
    }
    fields.update(overrides)
    with clone_api.db.get_session() as session:
        session.add(clone_api.models.TemplatePackRow(**fields))
        session.commit()
    return pack_id


def _pack_row(clone_api: SimpleNamespace, pack_id: str) -> object:
    with clone_api.db.get_session() as session:
        return session.get(clone_api.models.TemplatePackRow, pack_id)


def test_clone_refuses_a_draft_and_does_not_copy_a_clear_pack(
    clone_api: SimpleNamespace,
) -> None:
    client = clone_api.client
    owner = _headers("user-owner")
    created = client.post(
        "/api/v1/engagements",
        headers=owner,
        json={"name": "Clone target", "client": "Acme", "industry": "generic"},
    )
    assert created.status_code == 200
    engagement_id = created.json()["id"]
    before_streams = [
        row["id"]
        for row in client.get(
            f"/api/v1/engagements/{engagement_id}", headers=owner
        ).json()["valueStreams"]
    ]

    refused_id = _store_pack(clone_api)
    refused = client.post(
        f"/api/v1/engagements/{engagement_id}/packs/{refused_id}/clone",
        headers=owner,
    )
    assert refused.status_code == 409
    assert refused.json()["detail"] == [DRAFT, LICENCE, MAPPING]
    refused_row = _pack_row(clone_api, refused_id)
    assert refused_row.status == "draft"
    assert refused_row.licence_verified_at is None
    assert refused_row.mapping_draft is True

    clear_id = _store_pack(
        clone_api,
        status="published",
        licence_verified_at="2026-11-24T00:00:00+00:00",
        mapping_draft=False,
    )
    pending = client.post(
        f"/api/v1/engagements/{engagement_id}/packs/{clear_id}/clone",
        headers=owner,
    )
    assert pending.status_code == 501
    assert pending.json()["detail"] == "Pack clone is not built"
    clear_row = _pack_row(clone_api, clear_id)
    assert clear_row.status == "published"
    assert clear_row.licence_verified_at == "2026-11-24T00:00:00+00:00"
    assert clear_row.mapping_draft is False
    after = client.get(f"/api/v1/engagements/{engagement_id}", headers=owner)
    assert after.status_code == 200
    assert [row["id"] for row in after.json()["valueStreams"]] == before_streams

    missing = client.post(
        f"/api/v1/engagements/{engagement_id}/packs/missing-pack/clone",
        headers=owner,
    )
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Template pack not found"

    signed_in = client.get(
        "/api/v1/engagements", headers=_headers("user-stakeholder", "stakeholder")
    )
    assert signed_in.status_code == 200
    added = client.post(
        f"/api/v1/engagements/{engagement_id}/participants",
        headers=owner,
        json={
            "userId": "user-stakeholder",
            "displayName": "Stakeholder",
            "role": "stakeholder",
        },
    )
    assert added.status_code == 200
    stakeholder = client.post(
        f"/api/v1/engagements/{engagement_id}/packs/{clear_id}/clone",
        headers=_headers("user-stakeholder", "stakeholder"),
    )
    assert stakeholder.status_code == 403

    outsider = client.post(
        f"/api/v1/engagements/{engagement_id}/packs/{clear_id}/clone",
        headers=_headers("user-outsider"),
    )
    assert outsider.status_code == 404
    assert outsider.json()["detail"] == "Engagement not found"
