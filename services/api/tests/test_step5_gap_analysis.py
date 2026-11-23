"""Unit + integration tests for Step 5 (Gap Analysis / Alignment)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi import HTTPException

API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, API_DIR)

from db_models import EngagementRow, TeleologyRowDB
from reality_router import _goals_from_teleology_row, _reality_baseline_industry
from stream_ids import validate_stream_or_custom


def test_unit_validate_stream_accepts_custom_for_gap_analysis() -> None:
    assert validate_stream_or_custom("o2c") == "o2c"
    assert (
        validate_stream_or_custom("custom-gap-demo") == "custom-gap-demo"
    )
    with pytest.raises(HTTPException) as exc:
        validate_stream_or_custom("BAD!")
    assert exc.value.status_code == 400


def test_unit_reality_baseline_industry_and_objectives_projection() -> None:
    eng = EngagementRow(
        id="eng-s5",
        name="S5",
        client="C",
        industry="generic",
        status="active",
        participants=[],
        value_streams_config=[
            {
                "type": "o2c",
                "origin": "copied",
                "sourceIndustry": "telecom",
            }
        ],
        created_at="2026-11-22T00:00:00Z",
        updated_at="2026-11-22T00:00:00Z",
    )
    assert _reality_baseline_industry(eng, "o2c") == "telecom"
    assert _reality_baseline_industry(eng, "p2p") == "generic"

    row = TeleologyRowDB(
        id="tel-1",
        engagement_id="eng-s5",
        stream_type="o2c",
        goals=[],
        gaps=[],
        ambitions=[],
        org_ambitions={},
        objectives=[{"id": "obj-1", "statement": "Cut cycle time"}],
        approval_status="draft",
        updated_at="2026-11-22T00:00:00Z",
    )
    assert _goals_from_teleology_row(row) == ["Cut cycle time"]


def _client():
    from fastapi.testclient import TestClient

    from main import app

    return TestClient(app)


def test_step5_alignment_includes_custom_stream() -> None:
    client = _client()
    headers = {"X-OTS-Role": "consultant"}
    created = client.post(
        "/api/v1/engagements",
        json={"name": "Step5", "client": "Epsilon", "industry": "generic"},
        headers=headers,
    )
    assert created.status_code == 200
    eng = created.json()
    eng_id = eng["id"]

    cfg = client.patch(
        f"/api/v1/engagements/{eng_id}/config",
        json={
            "industry": "generic",
            "enterpriseFunctions": eng["enterpriseFunctions"],
            "valueStreams": [
                {
                    "type": "o2c",
                    "label": "Order to Cash",
                    "enabled": True,
                    "origin": "native",
                },
                {
                    "type": "custom-gap-demo",
                    "label": "Gap Demo",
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

    report = client.get(f"/api/v1/alignment/{eng_id}", headers=headers)
    assert report.status_code == 200, report.text
    stream_types = {s["streamType"] for s in report.json()["streams"]}
    assert "custom-gap-demo" in stream_types

    custom = next(
        s for s in report.json()["streams"] if s["streamType"] == "custom-gap-demo"
    )
    assert len(custom["units"]) >= 1
    # Units sorted by score ascending is a UI concern; API returns scoreable units.
    assert all("score" in u for u in custom["units"])
