"""Losing the race to seed connector rows is not a failed load.

The connectors page opens two GETs at once and both seed. The loser used to
raise `IntegrityError` on the connection-row primary key, which reached the
browser as status 0 and became "Couldn't load this workspace" (PB-076, R-29).

`_has_state` is the seam these tests hold open. Patching it to report "no
rows" while rows exist puts a call on the losing side of the race in one
process, deterministically, and the code path under test is the real one:
read, see nothing, insert, collide, recover.
"""

from __future__ import annotations

import importlib
import os
import sys
import uuid
from collections.abc import Callable, Iterator
from types import SimpleNamespace

import psycopg
import pytest
from fastapi import HTTPException
from psycopg import sql
from sqlalchemy.exc import IntegrityError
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
    "process_targets",
    "connector_clients",
    "connectors_router",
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
def connectors_api() -> Iterator[SimpleNamespace]:
    db_name = f"ots_conn_seed_{uuid.uuid4().hex[:8]}"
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

    try:
        yield SimpleNamespace(
            db=imported["db"],
            db_models=imported["db_models"],
            router=imported["connectors_router"],
        )
    finally:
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


def _seed_engagement(api: SimpleNamespace) -> str:
    engagement_id = f"eng-{uuid.uuid4().hex[:8]}"
    timestamp = api.db.now_iso()
    with Session(api.db.engine) as session:
        session.add(
            api.db_models.EngagementRow(
                id=engagement_id,
                name="Connector seed",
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
        session.commit()
    return engagement_id


def _counts(api: SimpleNamespace, engagement_id: str) -> tuple[int, int]:
    models = api.db_models
    with Session(api.db.engine) as session:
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
    return connections, mappings


def _blind(
    api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, *, times: int | None
) -> None:
    """Make `_has_state` report no rows for the first `times` calls.

    `times=None` blinds every call, which is a constraint failure with nothing
    behind it rather than a lost race.
    """
    real: Callable[..., bool] = api.router._has_state
    seen = {"n": 0}

    def fake(session: object, engagement_id: str) -> bool:
        seen["n"] += 1
        if times is None or seen["n"] <= times:
            return False
        return real(session, engagement_id)

    monkeypatch.setattr(api.router, "_has_state", fake)


def test_a_first_visit_seeds_one_set_of_rows(connectors_api: SimpleNamespace) -> None:
    api = connectors_api
    engagement_id = _seed_engagement(api)

    with Session(api.db.engine) as session:
        api.router._ensure_state(session, engagement_id)

    expected_mappings = len(api.router.DEFAULT_MAPPINGS)
    assert _counts(api, engagement_id) == (
        len(api.router.CONNECTOR_TYPES),
        expected_mappings,
    )


def test_a_second_call_adds_nothing(connectors_api: SimpleNamespace) -> None:
    api = connectors_api
    engagement_id = _seed_engagement(api)

    for _ in range(2):
        with Session(api.db.engine) as session:
            api.router._ensure_state(session, engagement_id)

    assert _counts(api, engagement_id) == (
        len(api.router.CONNECTOR_TYPES),
        len(api.router.DEFAULT_MAPPINGS),
    )


def test_losing_the_race_serves_the_winners_rows(
    connectors_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = connectors_api
    engagement_id = _seed_engagement(api)

    # The winner.
    with Session(api.db.engine) as session:
        api.router._ensure_state(session, engagement_id)
    before = _counts(api, engagement_id)

    # The loser: it read before the winner committed, so it still inserts.
    _blind(api, monkeypatch, times=1)
    with Session(api.db.engine) as session:
        api.router._ensure_state(session, engagement_id)

    assert _counts(api, engagement_id) == before


def test_the_loser_can_still_read_the_rows_it_did_not_write(
    connectors_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = connectors_api
    engagement_id = _seed_engagement(api)
    with Session(api.db.engine) as session:
        api.router._ensure_state(session, engagement_id)

    _blind(api, monkeypatch, times=1)
    with Session(api.db.engine) as session:
        api.router._ensure_state(session, engagement_id)
        rows = session.exec(
            select(api.db_models.ConnectorConnectionRow).where(
                api.db_models.ConnectorConnectionRow.engagement_id == engagement_id
            )
        ).all()

    assert {row.connector_type for row in rows} == set(api.router.CONNECTOR_TYPES)


def test_an_integrity_error_with_no_rows_behind_it_still_raises(
    connectors_api: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = connectors_api
    engagement_id = _seed_engagement(api)
    with Session(api.db.engine) as session:
        api.router._ensure_state(session, engagement_id)

    _blind(api, monkeypatch, times=None)
    with Session(api.db.engine) as session:
        with pytest.raises(IntegrityError):
            api.router._ensure_state(session, engagement_id)


def test_an_unknown_engagement_is_not_found_and_seeds_nothing(
    connectors_api: SimpleNamespace,
) -> None:
    api = connectors_api
    missing = f"eng-{uuid.uuid4().hex[:8]}"

    with Session(api.db.engine) as session:
        with pytest.raises(HTTPException) as caught:
            api.router._ensure_state(session, missing)

    assert caught.value.status_code == 404
    assert _counts(api, missing) == (0, 0)
