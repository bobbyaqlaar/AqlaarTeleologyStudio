from __future__ import annotations

import importlib
import sys
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine

from agent_schedule import (
    require_cron_secret,
    is_within_floor,
    mark_run_failure,
    mark_run_success,
)
from db_models import AgentScheduleRow


def test_select_due_schedules_db_limits_and_orders() -> None:
    from datetime import timezone
    from agent_schedule import select_due_schedules

    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}
    )
    # Create only AgentScheduleRow table to avoid DB-specific types elsewhere.
    AgentScheduleRow.__table__.create(engine)

    now = datetime(2026, 8, 17, 12, 0, tzinfo=timezone.utc)

    rows = [
        AgentScheduleRow(
            id="r1",
            engagement_id="e1",
            stream_type="s",
            job_type="process-tags",
            enabled=True,
            next_due_at=None,
        ),
        AgentScheduleRow(
            id="r2",
            engagement_id="e1",
            stream_type="s",
            job_type="ontology-links",
            enabled=True,
            next_due_at=now - timedelta(hours=1),
        ),
        AgentScheduleRow(
            id="r3",
            engagement_id="e1",
            stream_type="s",
            job_type="process-tags-2",
            enabled=True,
            next_due_at=now + timedelta(hours=2),
        ),
        AgentScheduleRow(
            id="r4",
            engagement_id="e1",
            stream_type="s",
            job_type="process-tags-3",
            enabled=False,
            next_due_at=now - timedelta(hours=1),
        ),
    ]

    with Session(engine) as session:
        for r in rows:
            session.add(r)
        session.commit()

        due = select_due_schedules(session, now=now, limit=2)

        # Expect null next_due_at first, then earliest due, limited to 2 rows.
        assert [r.id for r in due] == ["r1", "r2"]


def _fake_row(
    *,
    interval_hours: int = 24,
    last_run_at: datetime | None = None,
    next_due_at: datetime | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        interval_hours=interval_hours,
        last_run_at=last_run_at,
        next_due_at=next_due_at,
    )


def test_mark_success_sets_next_due_by_interval() -> None:
    now = datetime(2026, 8, 17, 12, 0, tzinfo=timezone.utc)
    row = _fake_row(interval_hours=24, last_run_at=None, next_due_at=now)

    mark_run_success(row, now)

    assert row.last_run_at == now
    assert row.next_due_at == now + timedelta(hours=24)


def test_mark_failure_backs_off_one_hour() -> None:
    now = datetime(2026, 8, 17, 12, 0, tzinfo=timezone.utc)
    row = _fake_row(interval_hours=24, next_due_at=now)

    mark_run_failure(row, now)

    assert row.next_due_at == now + timedelta(hours=1)


def test_within_floor() -> None:
    now = datetime(2026, 8, 17, 12, 0, tzinfo=timezone.utc)
    row = _fake_row(last_run_at=now - timedelta(minutes=2))

    assert is_within_floor(row, now) is True


def test_require_cron_secret_raises_503_when_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("OTS_CRON_SECRET", raising=False)

    with pytest.raises(HTTPException) as excinfo:
        require_cron_secret("anything")

    assert excinfo.value.status_code == 503


def test_require_cron_secret_raises_401_on_mismatch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OTS_CRON_SECRET", "good")

    with pytest.raises(HTTPException) as excinfo:
        require_cron_secret("bad")

    assert excinfo.value.status_code == 401


def _agents_test_client() -> TestClient:
    for name in [
        "auth",
        "db_models",
        "stream_ids",
        "org_themes",
        "models",
        "agent_schedule",
        "db",
        "audit",
        "bpmn_utils",
        "fuseki_client",
        "fuseki_safe",
        "scope",
        "solutions_router",
        "alignment_router",
        "llm",
    ]:
        sys.modules[name] = importlib.import_module(name)

    agents_router = importlib.import_module("agents_router")

    app = FastAPI()
    app.include_router(agents_router.router)
    return TestClient(app)


def test_run_due_endpoint_rejects_missing_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("OTS_CRON_SECRET", raising=False)

    response = _agents_test_client().post("/api/v1/agents/run-due")

    assert response.status_code == 503
    assert response.json() == {"detail": "OTS_CRON_SECRET is not configured"}


def test_run_due_endpoint_rejects_bad_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OTS_CRON_SECRET", "good")

    response = _agents_test_client().post(
        "/api/v1/agents/run-due",
        headers={"X-OTS-Cron-Secret": "bad"},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid cron secret"}


def test_upsert_schedule_row_enabling_sets_next_due() -> None:
    from agent_schedule import upsert_schedule_row

    now = datetime(2026, 8, 17, 12, 0, tzinfo=timezone.utc)

    row = upsert_schedule_row(
        None,
        engagement_id="eng-1",
        stream_type="o2c",
        job_type="process-tags",
        enabled=True,
        interval_hours=12,
        now=now,
    )

    assert row.engagement_id == "eng-1"
    assert row.stream_type == "o2c"
    assert row.job_type == "process-tags"
    assert row.enabled is True
    assert row.interval_hours == 12
    assert row.next_due_at == now
    assert row.updated_at == now


def test_run_due_persists_each_run_and_its_audit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PB-132: run_due now detaches its rows while the jobs run and merges them
    back afterwards, so the write-back is what this checks, not just the 200."""
    import agents_router
    from agent_schedule import upsert_schedule_row
    from db import get_session
    from db_models import AuditEventRow
    from main import app
    from sqlmodel import select

    client = TestClient(app)
    created = client.post(
        "/api/v1/engagements",
        json={"name": "PB-132 cron", "client": "Zeta", "industry": "generic"},
        headers={"X-OTS-Role": "consultant"},
    )
    assert created.status_code == 200, created.text
    eng_id = created.json()["id"]
    now = datetime.now(timezone.utc)
    with get_session() as session:
        row = upsert_schedule_row(
            None,
            engagement_id=eng_id,
            stream_type="o2c",
            job_type="process-tags",
            enabled=True,
            interval_hours=24,
            now=now - timedelta(hours=1),
        )
        session.add(row)
        session.commit()
        schedule_id = row.id

    real_select = agents_router.select_due_schedules

    def _only_this_engagement(session, *, now, limit=20):
        return [
            r
            for r in real_select(session, now=now, limit=1000)
            if r.engagement_id == eng_id
        ]

    async def _job(row, actor) -> str:
        return f"ran {row.job_type}"

    monkeypatch.setattr(agents_router, "select_due_schedules", _only_this_engagement)
    monkeypatch.setattr(agents_router, "_run_scheduled_job", _job)
    monkeypatch.setenv("OTS_CRON_SECRET", "good")

    response = client.post(
        "/api/v1/agents/run-due", headers={"X-OTS-Cron-Secret": "good"}
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["processed"], body["succeeded"], body["failed"]) == (1, 1, 0)
    assert body["results"][0]["detail"] == "ran process-tags"
    with get_session() as session:
        stored = session.get(AgentScheduleRow, schedule_id)
        assert stored.last_run_at is not None, "the run was not written back"
        assert stored.next_due_at - stored.last_run_at == timedelta(hours=24)
        audits = session.exec(
            select(AuditEventRow).where(
                AuditEventRow.action == "agent.schedule_run",
                AuditEventRow.artefact_id == schedule_id,
            )
        ).all()
    assert [a.detail["status"] for a in audits] == ["succeeded"], (
        "the run left no audit record"
    )
