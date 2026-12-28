"""Engagement list and reads follow the participant record."""

from __future__ import annotations

import asyncio
import importlib
import os
import sys
import uuid
from types import SimpleNamespace

import psycopg
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from psycopg import sql
from sqlmodel import SQLModel
from starlette.requests import Request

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
    "comments_router",
    "process_model_bpmn",
    "process_validation",
    "process_model_router",
]

_LEAKED_MODULES = ("main", "agents_router", "initiative_draft")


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
def membership_api() -> SimpleNamespace:
    db_name = f"ots_member_{uuid.uuid4().hex[:8]}"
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
    app.include_router(imported["comments_router"].router)
    app.include_router(imported["process_model_router"].router)
    app.include_router(imported["audit"].router)
    client = TestClient(app)

    try:
        yield SimpleNamespace(client=client)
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


def _request(
    *,
    method: str,
    path_params: dict[str, str],
    query: str = "",
    body: str | None = None,
) -> Request:
    raw = body.encode() if body is not None else b""
    sent = False

    async def receive() -> dict[str, object]:
        nonlocal sent
        if sent:
            return {"type": "http.request", "body": b""}
        sent = True
        return {"type": "http.request", "body": raw}

    headers: list[tuple[bytes, bytes]] = []
    if body is not None:
        headers.append((b"content-type", b"application/json"))
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": "/t",
        "raw_path": b"/t",
        "query_string": query.encode(),
        "headers": headers,
        "client": ("127.0.0.1", 123),
        "server": ("test", 80),
        "path_params": path_params,
    }
    return Request(scope, receive)


def test_member_ids_ignore_blank_and_non_objects() -> None:
    from membership import member_ids

    assert member_ids(
        [{"userId": "user-a"}, {"userId": "  "}, "nope", {"displayName": "x"}]
    ) == {"user-a"}
    assert member_ids(None) == set()


def test_two_engagement_ids_are_rejected_before_a_database_read() -> None:
    from membership import gate_engagement_access

    request = _request(
        method="POST",
        path_params={"engagement_id": "eng-a"},
        body='{"engagementId": "eng-b"}',
    )
    with pytest.raises(HTTPException) as denied:
        asyncio.run(gate_engagement_access(request))
    assert denied.value.status_code == 400
    assert denied.value.detail == "Engagement id mismatch"


def test_outsider_cannot_list_get_or_comment_until_added(
    membership_api: SimpleNamespace,
) -> None:
    client = membership_api.client
    owner = _headers("user-owner")
    outsider = _headers("user-outsider")

    created = client.post(
        "/api/v1/engagements",
        headers=owner,
        json={"name": "Owner only", "client": "Acme", "industry": "generic"},
    )
    assert created.status_code == 200
    engagement_id = created.json()["id"]
    assert created.json()["participants"] == [
        {
            "userId": "user-owner",
            "displayName": "user-owner",
            "role": "consultant",
        }
    ]

    listed = client.get("/api/v1/engagements", headers=outsider)
    assert listed.status_code == 200
    assert engagement_id not in {row["id"] for row in listed.json()}
    owner_list = client.get("/api/v1/engagements", headers=owner)
    assert engagement_id in {row["id"] for row in owner_list.json()}

    denied = client.get(f"/api/v1/engagements/{engagement_id}", headers=outsider)
    assert denied.status_code == 404
    assert denied.json()["detail"] == "Engagement not found"

    comment = client.post(
        "/api/v1/comments",
        headers=outsider,
        json={
            "engagementId": engagement_id,
            "streamType": "o2c",
            "targetId": "task-1",
            "targetLabel": "Take the order",
            "body": "foreign",
        },
    )
    assert comment.status_code == 404

    audit = client.get(f"/api/v1/audit/{engagement_id}", headers=outsider)
    assert audit.status_code == 404

    added = client.post(
        f"/api/v1/engagements/{engagement_id}/participants",
        headers=owner,
        json={
            "userId": "user-outsider",
            "displayName": "Outsider",
            "role": "stakeholder",
            "functionUnits": ["finance"],
        },
    )
    assert added.status_code == 200
    assert any(
        item["userId"] == "user-outsider" and item["functionUnits"] == ["finance"]
        for item in added.json()["participants"]
    )

    opened = client.get(f"/api/v1/engagements/{engagement_id}", headers=outsider)
    assert opened.status_code == 200

    refused_role = client.post(
        f"/api/v1/engagements/{engagement_id}/participants",
        headers=owner,
        json={
            "userId": "user-admin",
            "displayName": "Admin",
            "role": "administrator",
        },
    )
    assert refused_role.status_code == 422

    removed = client.delete(
        f"/api/v1/engagements/{engagement_id}/participants/user-outsider",
        headers=owner,
    )
    assert removed.status_code == 200
    last = client.delete(
        f"/api/v1/engagements/{engagement_id}/participants/user-owner",
        headers=owner,
    )
    assert last.status_code == 409
    still = client.get(f"/api/v1/engagements/{engagement_id}", headers=owner)
    assert still.status_code == 200


def test_process_actor_without_membership_is_hidden(
    membership_api: SimpleNamespace,
) -> None:
    client = membership_api.client
    owner = _headers("user-actor-owner")
    outsider = _headers("user-actor-outsider")
    created = client.post(
        "/api/v1/engagements",
        headers=owner,
        json={"name": "Actors", "client": "Acme", "industry": "generic"},
    )
    assert created.status_code == 200
    engagement_id = created.json()["id"]

    actor = client.post(
        "/api/v1/process-model/actors",
        headers=owner,
        json={
            "name": "Billing",
            "functionUnit": "finance",
            "engagementId": engagement_id,
        },
    )
    assert actor.status_code == 200
    actor_id = actor.json()["id"]

    hidden = client.get(
        f"/api/v1/process-model/actors?engagementId={engagement_id}",
        headers=outsider,
    )
    assert hidden.status_code == 404
    unscoped = client.get("/api/v1/process-model/actors", headers=outsider)
    assert unscoped.status_code == 200
    assert actor_id not in {row["id"] for row in unscoped.json()}

    deleted = client.delete(
        f"/api/v1/process-model/actors/{actor_id}", headers=outsider
    )
    assert deleted.status_code == 404
    still = client.get(
        f"/api/v1/process-model/actors?engagementId={engagement_id}",
        headers=owner,
    )
    assert actor_id in {row["id"] for row in still.json()}


def test_function_unit_header_does_not_grant_scope(
    membership_api: SimpleNamespace,
) -> None:
    client = membership_api.client
    owner = _headers("user-scope-owner")
    created = client.post(
        "/api/v1/engagements",
        headers=owner,
        json={"name": "Scope", "client": "Acme", "industry": "generic"},
    )
    assert created.status_code == 200
    engagement_id = created.json()["id"]
    signed_in = client.get(
        "/api/v1/engagements", headers=_headers("user-scoped", role="stakeholder")
    )
    assert signed_in.status_code == 200
    added = client.post(
        f"/api/v1/engagements/{engagement_id}/participants",
        headers=owner,
        json={
            "userId": "user-scoped",
            "displayName": "Scoped",
            "role": "stakeholder",
            "functionUnits": ["sales"],
        },
    )
    assert added.status_code == 200

    stakeholder = {
        **_headers("user-scoped", role="stakeholder"),
        "X-OTS-Function-Units": "finance",
    }
    allowed = client.post(
        "/api/v1/comments",
        headers=stakeholder,
        json={
            "engagementId": engagement_id,
            "streamType": "o2c",
            "targetId": "task-sales",
            "targetLabel": "Sell",
            "functionUnit": "sales",
            "body": "in scope",
        },
    )
    assert allowed.status_code == 200, allowed.text
    refused = client.post(
        "/api/v1/comments",
        headers=stakeholder,
        json={
            "engagementId": engagement_id,
            "streamType": "o2c",
            "targetId": "task-finance",
            "targetLabel": "Bill",
            "functionUnit": "finance",
            "body": "header said finance",
        },
    )
    assert refused.status_code == 403
    assert refused.json()["detail"] == "Outside function-unit scope"
