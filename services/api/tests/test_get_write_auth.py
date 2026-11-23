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
from sqlmodel import Session, SQLModel, select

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
    "org_themes",
    "agent_schedule",
    "fuseki_client",
    "fuseki_safe",
    "bpmn_utils",
    "connector_clients",
    "engagements_router",
    "teleology_router",
    "process_router",
    "connectors_router",
    "comments_router",
    "alignment_router",
    "reality_router",
    "solutions_router",
    "process_model_bpmn",
    "process_validation",
    "process_model_router",
]


# Imported by later files (`from main import app`). A session fixture used to
# leave the required-mode copies in sys.modules until the whole run ended.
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
def required_get_write_api() -> SimpleNamespace:
    db_name = f"ots_get_write_{uuid.uuid4().hex[:8]}"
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
    os.environ["OTS_AUTH_MODE"] = "required"
    os.environ["OTS_OIDC_ISSUER"] = "http://localhost:8081/realms/ots"

    _clear_api_modules()
    imported: dict[str, object] = {}
    for name in MODULE_NAMES:
        module = importlib.import_module(f"services.api.{name}")
        imported[name] = module
        sys.modules[name] = module
    imported["db"].init_db()

    app = FastAPI()
    app.include_router(imported["engagements_router"].router)
    app.include_router(imported["teleology_router"].router)
    app.include_router(imported["process_router"].router)
    app.include_router(imported["connectors_router"].router)
    app.include_router(imported["comments_router"].router)
    app.include_router(imported["alignment_router"].router)
    app.include_router(imported["reality_router"].router)
    app.include_router(imported["solutions_router"].router)
    app.include_router(imported["process_model_router"].router)
    app.include_router(imported["audit"].router)
    client = TestClient(app)

    try:
        yield SimpleNamespace(client=client, db=imported["db"], db_models=imported["db_models"])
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


def _seed_loaded_engagement(api: SimpleNamespace) -> str:
    engagement_id = f"eng-{uuid.uuid4().hex[:8]}"
    timestamp = api.db.now_iso()
    with Session(api.db.engine) as session:
        session.add(
            api.db_models.EngagementRow(
                id=engagement_id,
                name="GET-write seed",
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
            api.db_models.ValueStreamRow(
                id=f"stream-o2c-{uuid.uuid4().hex[:8]}",
                engagement_id=engagement_id,
                type="o2c",
                baseline_id="baseline-o2c",
                baseline_loaded=True,
            )
        )
        session.commit()
    return engagement_id


def _row_counts(api: SimpleNamespace, engagement_id: str) -> tuple[int, int, int, int]:
    models = api.db_models
    with Session(api.db.engine) as session:
        teleology = len(
            session.exec(
                select(models.TeleologyRowDB).where(
                    models.TeleologyRowDB.engagement_id == engagement_id
                )
            ).all()
        )
        process = len(
            session.exec(
                select(models.ProcessStateRow).where(
                    models.ProcessStateRow.engagement_id == engagement_id
                )
            ).all()
        )
        connections = len(
            session.exec(
                select(models.ConnectorConnectionRow).where(
                    models.ConnectorConnectionRow.engagement_id == engagement_id
                )
            ).all()
        )
        mappings = len(
            session.exec(
                select(models.ConnectorMappingRow).where(
                    models.ConnectorMappingRow.engagement_id == engagement_id
                )
            ).all()
        )
    return teleology, process, connections, mappings


@pytest.mark.parametrize(
    ("path_suffix", "index"),
    [
        ("/api/v1/teleology/{id}", 0),
        ("/api/v1/process/{id}/o2c", 1),
        ("/api/v1/connectors/{id}", 2),
        ("/api/v1/connectors/{id}/mappings", 3),
    ],
)
def test_required_mode_get_write_routes_401_without_bearer(
    required_get_write_api: SimpleNamespace,
    path_suffix: str,
    index: int,
) -> None:
    engagement_id = _seed_loaded_engagement(required_get_write_api)
    before = _row_counts(required_get_write_api, engagement_id)

    response = required_get_write_api.client.get(
        path_suffix.replace("{id}", engagement_id)
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Bearer token required"}
    after = _row_counts(required_get_write_api, engagement_id)
    assert after == before
    assert after[index] == 0


@pytest.mark.parametrize(
    "path_suffix",
    [
        "/api/v1/comments/{id}/open",
        "/api/v1/comments/{id}/o2c",
        "/api/v1/alignment/{id}",
        "/api/v1/reality/{id}/o2c",
        "/api/v1/solutions/{id}/options",
        "/api/v1/solutions/{id}/initiatives",
        "/api/v1/process-model/actors",
        "/api/v1/process-model/methods",
        "/api/v1/process-model/{id}/o2c",
        "/api/v1/process-model/{id}/o2c/validate",
        "/api/v1/process-model/{id}/o2c/bpmn",
        "/api/v1/audit/{id}",
        "/api/v1/audit/{id}/export.csv",
    ],
)
def test_required_mode_tenant_read_gets_401_without_bearer(
    required_get_write_api: SimpleNamespace,
    path_suffix: str,
) -> None:
    engagement_id = _seed_loaded_engagement(required_get_write_api)

    response = required_get_write_api.client.get(
        path_suffix.replace("{id}", engagement_id)
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Bearer token required"}
