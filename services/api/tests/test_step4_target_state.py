"""Unit + integration tests for Step 4 (Target State / Teleology)."""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from agents_router import _draft_context_industry
from db_models import EngagementRow, TeleologyRowDB
from stream_ids import validate_stream_or_custom
from teleology_router import (
    _normalize_objectives,
    _objectives_from_goals,
    add_draft,
)


def test_unit_validate_stream_accepts_custom_for_teleology() -> None:
    assert validate_stream_or_custom("o2c") == "o2c"
    assert (
        validate_stream_or_custom("custom-partner-onboarding")
        == "custom-partner-onboarding"
    )
    with pytest.raises(HTTPException) as exc:
        validate_stream_or_custom("BAD!")
    assert exc.value.status_code == 400


def test_unit_draft_context_uses_source_industry_for_copied() -> None:
    eng = EngagementRow(
        id="eng-s4",
        name="S4",
        client="C",
        industry="generic",
        status="active",
        participants=[],
        value_streams_config=[
            {
                "type": "o2c",
                "origin": "copied",
                "sourceIndustry": "telecom",
            },
            {"type": "p2p", "origin": "native"},
        ],
        created_at="2026-11-22T00:00:00Z",
        updated_at="2026-11-22T00:00:00Z",
    )
    assert _draft_context_industry(eng, "o2c") == "telecom"
    assert _draft_context_industry(eng, "p2p") == "generic"


def test_unit_drafted_goals_are_added_once_and_only_as_text() -> None:
    row = TeleologyRowDB(
        id="tel-1",
        engagement_id="eng-s4",
        stream_type="o2c",
        objectives=[{"id": "obj-1", "statement": "Bill sooner", "kpi": "days"}],
        # Already out of step, as a draft before PB-143 left it.
        goals=["Something nobody can see"],
        updated_at="2026-12-25T00:00:00Z",
    )
    drafted = ["  BILL SOONER ", "", "   ", None, "Cut rework", "cut rework", " Ship "]
    add_draft(row, {"goals": drafted})
    assert [o["statement"] for o in row.objectives] == [
        "Bill sooner",
        "Cut rework",
        "Ship",
    ]
    assert (row.objectives[0]["id"], row.objectives[0]["kpi"]) == ("obj-1", "days")
    assert row.goals == ["Bill sooner", "Cut rework", "Ship"]


def test_unit_a_draft_removes_nothing_it_does_not_mention() -> None:
    row = TeleologyRowDB(
        id="tel-1",
        engagement_id="eng-s4",
        stream_type="o2c",
        gaps=["No owner"],
        ambitions=[" As typed "],
        org_ambitions={"cost": ["Fewer credit notes"], "cx": ["One call"]},
        updated_at="2026-12-27T00:00:00Z",
    )
    add_draft(row, {"gaps": ["no owner ", None, " Late "], "orgAmbitions": {"cx": []}})
    assert row.gaps == ["No owner", "Late"]
    assert row.ambitions == [" As typed "]
    assert row.org_ambitions == {
        "revenue": [],
        "cost": ["Fewer credit notes"],
        "cx": ["One call"],
        "ttm": [],
        "ix": [],
        "risk": [],
        "brand": [],
    }


def test_unit_objectives_normalize_and_project_goals() -> None:
    raw = [
        {
            "id": "obj-1",
            "statement": " Cut cycle time ",
            "kpi": "days",
            "currentValue": "12",
            "targetValue": "5",
            "horizon": "Q2",
            "ownerFunctionId": "operations",
        },
        {"id": "blank", "statement": "   "},
    ]
    normalized = _normalize_objectives(raw)
    assert len(normalized) == 1
    assert normalized[0]["statement"] == "Cut cycle time"
    assert normalized[0]["kpi"] == "days"
    assert normalized[0]["ownerFunctionId"] == "operations"
    syn = _objectives_from_goals(["Keep legacy goal"])
    assert syn[0]["statement"] == "Keep legacy goal"
    assert syn[0]["kpi"] is None


def _client():
    from fastapi.testclient import TestClient

    from main import app

    return TestClient(app)


def test_step4_objectives_round_trip_and_custom_function_row() -> None:
    client = _client()
    headers = {"X-OTS-Role": "consultant"}
    created = client.post(
        "/api/v1/engagements",
        json={"name": "Step4", "client": "Delta", "industry": "generic"},
        headers=headers,
    )
    assert created.status_code == 200
    eng = created.json()
    eng_id = eng["id"]

    cfg = client.patch(
        f"/api/v1/engagements/{eng_id}/config",
        json={
            "industry": "generic",
            "enterpriseFunctions": eng["enterpriseFunctions"]
            + [
                {
                    "id": "custom-field-ops",
                    "label": "Field Operations",
                    "standardId": None,
                    "isCustom": True,
                    "token": "fn-operations",
                }
            ],
            "valueStreams": [
                {
                    "type": "o2c",
                    "label": "Order to Cash",
                    "enabled": True,
                    "origin": "native",
                },
                {
                    "type": "custom-target-outcomes",
                    "label": "Target Outcomes Demo",
                    "enabled": True,
                    "origin": "custom",
                    "sourceIndustry": None,
                },
            ],
            "autoLoadTemplates": True,
        },
        headers=headers,
    )
    assert cfg.status_code == 200, cfg.text

    matrix = client.get(f"/api/v1/teleology/{eng_id}", headers=headers)
    assert matrix.status_code == 200
    rows = matrix.json()["rows"]
    stream_types = {row["streamType"] for row in rows}
    assert "custom-target-outcomes" in stream_types
    custom_row = next(
        row
        for row in rows
        if row["streamType"] == "custom-target-outcomes"
        and row.get("functionUnit") is None
    )

    patched = client.patch(
        f"/api/v1/teleology/{eng_id}/rows/{custom_row['id']}",
        json={
            "objectives": [
                {
                    "id": "obj-cycle",
                    "statement": "Reduce onboarding days",
                    "kpi": "calendar days",
                    "currentValue": "21",
                    "targetValue": "7",
                    "horizon": "90 days",
                    "ownerFunctionId": "custom-field-ops",
                }
            ],
            "gaps": ["No SLA owner"],
            "ambitions": ["Best-in-class partner experience"],
        },
        headers=headers,
    )
    assert patched.status_code == 200, patched.text
    body = patched.json()
    assert body["goals"] == ["Reduce onboarding days"]
    assert len(body["objectives"]) == 1
    assert body["objectives"][0]["kpi"] == "calendar days"
    assert body["objectives"][0]["ownerFunctionId"] == "custom-field-ops"

    add = client.post(
        f"/api/v1/teleology/{eng_id}/rows",
        json={
            "streamType": "custom-target-outcomes",
            "functionUnit": "custom-field-ops",
        },
        headers=headers,
    )
    assert add.status_code == 200, add.text
    assert add.json()["functionUnit"] == "custom-field-ops"

    bad = client.post(
        f"/api/v1/teleology/{eng_id}/rows",
        json={
            "streamType": "custom-target-outcomes",
            "functionUnit": "custom-not-declared",
        },
        headers=headers,
    )
    assert bad.status_code == 400
