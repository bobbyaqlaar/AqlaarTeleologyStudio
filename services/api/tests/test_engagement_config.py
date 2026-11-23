from __future__ import annotations

import importlib
import os
import sys
import uuid
from pathlib import Path
from types import SimpleNamespace

import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg import sql
from sqlmodel import SQLModel, Session, select

API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

ADMIN_DB_URL = "postgresql://ots:ots@localhost:5434/postgres"
MODULE_NAMES = [
    "auth",
    "db_models",
    "stream_ids",
    "function_units",
    "profiles",
    "models",
    "db",
    "audit",
    "scope",
    "agent_schedule",
    "fuseki_client",
    "fuseki_safe",
    "engagements_router",
]


# Later step tests import `main`. Drop it with the auth modules so a
# required-mode binding cannot outlive this file.
_LEAKED_MODULES = ("main", "agents_router", "initiative_draft")


def _clear_api_modules() -> None:
    for name in (*MODULE_NAMES, *_LEAKED_MODULES):
        sys.modules.pop(name, None)
        sys.modules.pop(f"services.api.{name}", None)
    SQLModel.metadata.clear()


def _drop_database(db_name: str) -> None:
    with psycopg.connect(ADMIN_DB_URL, autocommit=True) as conn:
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
def engagement_api() -> SimpleNamespace:
    yield from _engagement_api_fixture(auth_mode="off", oidc_issuer=None)


@pytest.fixture(scope="module")
def optional_auth_engagement_api() -> SimpleNamespace:
    yield from _engagement_api_fixture(
        auth_mode="optional",
        oidc_issuer="http://localhost:8081/realms/ots",
    )


@pytest.fixture(scope="module")
def required_auth_engagement_api() -> SimpleNamespace:
    yield from _engagement_api_fixture(
        auth_mode="required",
        oidc_issuer="http://localhost:8081/realms/ots",
    )


def _engagement_api_fixture(
    *, auth_mode: str, oidc_issuer: str | None
) -> SimpleNamespace:
    db_name = f"ots_eng_cfg_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(ADMIN_DB_URL, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(
                sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db_name))
            )

    previous_db_url = os.environ.get("OTS_DATABASE_URL")
    previous_auth_mode = os.environ.get("OTS_AUTH_MODE")
    previous_oidc = os.environ.get("OTS_OIDC_ISSUER")
    os.environ["OTS_DATABASE_URL"] = (
        f"postgresql+psycopg://ots:ots@localhost:5434/{db_name}"
    )
    os.environ["OTS_AUTH_MODE"] = auth_mode
    if oidc_issuer is None:
        os.environ.pop("OTS_OIDC_ISSUER", None)
    else:
        os.environ["OTS_OIDC_ISSUER"] = oidc_issuer

    _clear_api_modules()
    imported: dict[str, object] = {}
    for name in MODULE_NAMES[:-1]:
        module = importlib.import_module(f"services.api.{name}")
        imported[name] = module
        sys.modules[name] = module
    engagements_router = importlib.import_module("services.api.engagements_router")
    sys.modules["engagements_router"] = engagements_router
    imported["db"].init_db()

    app = FastAPI()
    app.include_router(engagements_router.router)
    client = TestClient(app)

    try:
        yield SimpleNamespace(
            client=client,
            db=imported["db"],
            db_models=imported["db_models"],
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


def _create_engagement(client: TestClient) -> dict:
    response = client.post(
        "/api/v1/engagements",
        json={"name": "Config test", "client": "Acme", "industry": "generic"},
    )
    assert response.status_code == 200
    return response.json()


def _full_stream_payload(streams: list[dict], *, function_units: list[str]) -> dict:
    return {"functionUnits": function_units, "valueStreams": streams}


def _seed_engagement_row(engagement_api: SimpleNamespace) -> str:
    engagement_id = f"eng-{uuid.uuid4().hex[:8]}"
    timestamp = engagement_api.db.now_iso()
    with Session(engagement_api.db.engine) as session:
        session.add(
            engagement_api.db_models.EngagementRow(
                id=engagement_id,
                name="Seeded config test",
                client="Acme",
                industry="generic",
                status="draft",
                participants=[],
                function_units=["sales"],
                value_streams_config=[
                    {"type": "o2c", "label": "Order to Cash", "enabled": True}
                ],
                created_at=timestamp,
                updated_at=timestamp,
            )
        )
        session.add(
            engagement_api.db_models.ValueStreamRow(
                id=f"stream-o2c-{uuid.uuid4().hex[:8]}",
                engagement_id=engagement_id,
                type="o2c",
                baseline_id="baseline-o2c",
            )
        )
        session.commit()
    return engagement_id


def test_progress_allows_missing_bearer_in_optional_mode(
    optional_auth_engagement_api: SimpleNamespace,
) -> None:
    engagement = _create_engagement(optional_auth_engagement_api.client)

    response = optional_auth_engagement_api.client.get(
        f"/api/v1/engagements/{engagement['id']}/progress"
    )

    assert response.status_code == 200


def test_progress_requires_bearer_in_required_mode(
    required_auth_engagement_api: SimpleNamespace,
) -> None:
    engagement_id = _seed_engagement_row(required_auth_engagement_api)

    response = required_auth_engagement_api.client.get(
        f"/api/v1/engagements/{engagement_id}/progress"
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Bearer token required"}


def test_list_requires_bearer_in_required_mode(
    required_auth_engagement_api: SimpleNamespace,
) -> None:
    response = required_auth_engagement_api.client.get("/api/v1/engagements")

    assert response.status_code == 401
    assert response.json() == {"detail": "Bearer token required"}


def test_get_by_id_requires_bearer_in_required_mode(
    required_auth_engagement_api: SimpleNamespace,
) -> None:
    engagement_id = _seed_engagement_row(required_auth_engagement_api)

    response = required_auth_engagement_api.client.get(
        f"/api/v1/engagements/{engagement_id}"
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Bearer token required"}


def test_rejects_empty_function_units(engagement_api: SimpleNamespace) -> None:
    engagement = _create_engagement(engagement_api.client)

    response = engagement_api.client.patch(
        f"/api/v1/engagements/{engagement['id']}/config",
        json=_full_stream_payload(
            [{"type": "o2c", "label": "Order to Cash", "enabled": True}],
            function_units=[],
        ),
    )

    assert response.status_code == 422
    assert "functionUnits" in response.text


def test_rejects_unknown_function_unit(engagement_api: SimpleNamespace) -> None:
    engagement = _create_engagement(engagement_api.client)

    response = engagement_api.client.patch(
        f"/api/v1/engagements/{engagement['id']}/config",
        json=_full_stream_payload(
            [{"type": "o2c", "label": "Order to Cash", "enabled": True}],
            function_units=["sales", "unknown_unit"],
        ),
    )

    assert response.status_code == 422
    assert "unknown_unit" in response.text


def test_rejects_zero_enabled_streams(engagement_api: SimpleNamespace) -> None:
    engagement = _create_engagement(engagement_api.client)

    response = engagement_api.client.patch(
        f"/api/v1/engagements/{engagement['id']}/config",
        json=_full_stream_payload(
            [{"type": "o2c", "label": "Order to Cash", "enabled": False}],
            function_units=["sales"],
        ),
    )

    assert response.status_code == 422
    assert "enabled" in response.text


def test_soft_disable_keeps_value_stream_row(
    engagement_api: SimpleNamespace,
) -> None:
    engagement = _create_engagement(engagement_api.client)
    engagement_id = engagement["id"]

    response = engagement_api.client.patch(
        f"/api/v1/engagements/{engagement_id}/config",
        json=_full_stream_payload(
            [
                {"type": "o2c", "label": "Order to Cash", "enabled": False},
                {"type": "p2p", "label": "Procure to Pay", "enabled": True},
            ],
            function_units=["sales", "finance"],
        ),
    )

    assert response.status_code == 200
    o2c_config = next(
        item for item in response.json()["valueStreamConfig"] if item["type"] == "o2c"
    )
    assert o2c_config["enabled"] is False

    get_response = engagement_api.client.get(f"/api/v1/engagements/{engagement_id}")
    assert get_response.status_code == 200
    o2c_stream = next(
        item for item in get_response.json()["valueStreams"] if item["type"] == "o2c"
    )
    assert o2c_stream["enabled"] is False
    assert o2c_stream["label"] == "Order to Cash"

    with Session(engagement_api.db.engine) as session:
        rows = session.exec(
            select(engagement_api.db_models.ValueStreamRow).where(
                engagement_api.db_models.ValueStreamRow.engagement_id == engagement_id,
                engagement_api.db_models.ValueStreamRow.type == "o2c",
            )
        ).all()

    assert len(rows) == 1


def test_get_defaults_missing_enabled_to_true(
    engagement_api: SimpleNamespace,
) -> None:
    engagement = _create_engagement(engagement_api.client)
    engagement_id = engagement["id"]

    with Session(engagement_api.db.engine) as session:
        row = session.get(engagement_api.db_models.EngagementRow, engagement_id)
        assert row is not None
        row.value_streams_config = [{"type": "o2c", "label": "Order to Cash"}]
        session.add(row)
        session.commit()

    response = engagement_api.client.get(f"/api/v1/engagements/{engagement_id}")

    assert response.status_code == 200
    o2c_config = next(
        item for item in response.json()["valueStreamConfig"] if item["type"] == "o2c"
    )
    o2c_stream = next(
        item for item in response.json()["valueStreams"] if item["type"] == "o2c"
    )
    assert o2c_config["enabled"] is True
    assert o2c_stream["enabled"] is True


def test_streams_order_respects_config(engagement_api: SimpleNamespace) -> None:
    engagement = _create_engagement(engagement_api.client)
    engagement_id = engagement["id"]

    with Session(engagement_api.db.engine) as session:
        row = session.get(engagement_api.db_models.EngagementRow, engagement_id)
        row.value_streams_config = [
            {"type": "p2p", "label": "Procure to Pay"},
            {"type": "o2c", "label": "Order to Cash"},
        ]
        session.add(row)
        session.commit()

    response = engagement_api.client.get(f"/api/v1/engagements/{engagement_id}")
    assert response.status_code == 200
    types = [s["type"] for s in response.json()["valueStreams"]]
    assert types.index("p2p") < types.index("o2c")
