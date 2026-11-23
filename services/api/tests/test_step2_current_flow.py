"""Unit and integration tests for Step 2 (Current Flow — End-to-End).

Pure tests (`test_unit_*`) run without Postgres; integration tests exercise
the FastAPI app against Postgres when available.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi import HTTPException

API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from db_models import EngagementRow
from process_model_router import (
    _allowed_function_units,
    _resolve_baseline_industry,
)
from stream_ids import validate_stream_or_custom


class _FakeSession:
    def __init__(self, engagement: EngagementRow | None) -> None:
        self._engagement = engagement

    def get(self, _model, _key):
        return self._engagement


def test_unit_resolve_baseline_industry_prefers_copied_source() -> None:
    eng = EngagementRow(
        id="eng-1",
        name="Test",
        client="Client",
        industry="generic",
        status="active",
        participants=[],
        value_streams_config=[
            {
                "type": "o2c",
                "label": "Order to Cash",
                "enabled": True,
                "origin": "copied",
                "sourceIndustry": "telecom",
            },
            {
                "type": "p2p",
                "label": "Procure to Pay",
                "enabled": True,
                "origin": "native",
                "sourceIndustry": None,
            },
        ],
        created_at="2026-11-22T00:00:00Z",
        updated_at="2026-11-22T00:00:00Z",
    )
    assert _resolve_baseline_industry(eng, "o2c") == "telecom"
    assert _resolve_baseline_industry(eng, "p2p") == "generic"
    assert _resolve_baseline_industry(eng, "c2m") == "generic"


def test_unit_allowed_function_units_includes_engagement_custom_functions() -> None:
    eng = EngagementRow(
        id="eng-2",
        name="Test",
        client="Client",
        industry="generic",
        status="active",
        participants=[],
        enterprise_functions=[
            {
                "id": "sales",
                "label": "Revenue Ops",
                "standardId": "sales",
                "isCustom": False,
                "token": "fn-sales",
            },
            {
                "id": "custom-field-ops",
                "label": "Field Operations",
                "standardId": None,
                "isCustom": True,
                "token": "fn-operations",
            },
        ],
        created_at="2026-11-22T00:00:00Z",
        updated_at="2026-11-22T00:00:00Z",
    )
    allowed = _allowed_function_units(_FakeSession(eng), "eng-2")
    assert "sales" in allowed
    assert "custom-field-ops" in allowed
    assert "custom-undeclared" not in allowed


def test_unit_validate_stream_or_custom_accepts_custom_and_rejects_bad() -> None:
    assert validate_stream_or_custom("o2c") == "o2c"
    assert validate_stream_or_custom("custom-partner-onboarding") == "custom-partner-onboarding"
    with pytest.raises(HTTPException) as exc_info:
        validate_stream_or_custom("INVALID_STREAM!")
    assert exc_info.value.status_code == 400


def _client():
    from fastapi.testclient import TestClient

    from main import app

    return TestClient(app)


def test_step2_custom_process_and_custom_function_actor() -> None:
    client = _client()
    headers = {"X-OTS-Role": "consultant"}
    created = client.post(
        "/api/v1/engagements",
        json={"name": "Step 2 Test", "client": "Beta", "industry": "generic"},
        headers=headers,
    )
    assert created.status_code == 200
    eng_id = created.json()["id"]

    cfg = client.patch(
        f"/api/v1/engagements/{eng_id}/config",
        json={
            "industry": "generic",
            "enterpriseFunctions": [
                {
                    "id": "sales",
                    "label": "Revenue Team",
                    "standardId": "sales",
                    "isCustom": False,
                    "token": "fn-sales",
                },
                {
                    "id": "custom-field-ops",
                    "label": "Field Operations",
                    "standardId": None,
                    "isCustom": True,
                    "token": "fn-operations",
                },
            ],
            "valueStreams": [
                {
                    "type": "o2c",
                    "label": "Order to Cash",
                    "enabled": True,
                    "origin": "native",
                },
                {
                    "type": "custom-partner-onboarding",
                    "label": "Partner Onboarding",
                    "enabled": True,
                    "origin": "custom",
                    "sourceIndustry": None,
                },
            ],
            "autoLoadTemplates": True,
        },
        headers=headers,
    )
    assert cfg.status_code == 200

    # Custom process state seeds blank BPMN XML cleanly
    state = client.get(
        f"/api/v1/process/{eng_id}/custom-partner-onboarding",
        headers=headers,
    )
    assert state.status_code == 200
    assert "StartEvent_custom-partner-onboarding" in state.json()["bpmnXml"]

    # Seed from baseline on custom process returns 400 explicitly
    seed = client.post(
        f"/api/v1/process-model/{eng_id}/custom-partner-onboarding/seed-from-baseline",
        headers=headers,
    )
    assert seed.status_code == 400

    # Create actor with engagement-declared custom enterprise function succeeds
    actor_ok = client.post(
        "/api/v1/process-model/actors",
        json={
            "name": "Field Lead",
            "functionUnit": "custom-field-ops",
            "engagementId": eng_id,
        },
        headers=headers,
    )
    assert actor_ok.status_code == 200
    assert actor_ok.json()["functionUnit"] == "custom-field-ops"

    # Undeclared custom function still fails closed with 400
    actor_bad = client.post(
        "/api/v1/process-model/actors",
        json={
            "name": "Ghost",
            "functionUnit": "custom-not-in-directory",
            "engagementId": eng_id,
        },
        headers=headers,
    )
    assert actor_bad.status_code == 400

    # Gap analysis works on custom process stream
    gaps = client.post(
        f"/api/v1/gaps/{eng_id}/custom-partner-onboarding/analyze",
        headers=headers,
    )
    assert gaps.status_code == 200
    assert isinstance(gaps.json()["suggestions"], list)
