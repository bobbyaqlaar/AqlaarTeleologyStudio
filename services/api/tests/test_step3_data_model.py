"""Unit + integration tests for Step 3 (Data Model / Ontology)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi import HTTPException

API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from db_models import EngagementRow
from ontology_router import _stream_origin_and_industry, _validate_stream
from stream_ids import validate_stream_or_custom


def test_unit_validate_stream_accepts_custom() -> None:
    assert validate_stream_or_custom("o2c") == "o2c"
    assert validate_stream_or_custom("custom-partner-onboarding") == (
        "custom-partner-onboarding"
    )
    _validate_stream("custom-partner-onboarding")
    with pytest.raises(HTTPException) as exc:
        _validate_stream("BAD!")
    assert exc.value.status_code == 400


def test_unit_stream_origin_and_industry_copied_and_custom(monkeypatch) -> None:
    eng = EngagementRow(
        id="eng-step3",
        name="S3",
        client="C",
        industry="generic",
        status="active",
        participants=[],
        value_streams_config=[
            {
                "type": "o2c",
                "label": "O2C",
                "enabled": True,
                "origin": "copied",
                "sourceIndustry": "telecom",
            },
            {
                "type": "custom-partner-onboarding",
                "label": "Partner",
                "enabled": True,
                "origin": "custom",
                "sourceIndustry": None,
            },
        ],
        created_at="2026-11-22T00:00:00Z",
        updated_at="2026-11-22T00:00:00Z",
    )

    class _Sess:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, _model, _key):
            return eng

    monkeypatch.setattr("ontology_router.get_session", lambda: _Sess())
    assert _stream_origin_and_industry("eng-step3", "o2c", "generic") == (
        "copied",
        "telecom",
    )
    assert _stream_origin_and_industry(
        "eng-step3", "custom-partner-onboarding", "generic"
    ) == ("custom", "generic")


def test_unit_blank_ontology_ttl_only_for_custom() -> None:
    import asyncio

    from fuseki_client import FusekiClient, FusekiError

    client = FusekiClient()

    async def _run() -> None:
        with pytest.raises(FusekiError) as exc:
            await client.seed_blank_ontology("urn:test", "o2c")
        assert exc.value.status_code == 400

    asyncio.run(_run())


def _client():
    from fastapi.testclient import TestClient

    from main import app

    return TestClient(app)


def test_step3_custom_process_initializes_blank_ontology() -> None:
    client = _client()
    headers = {"X-OTS-Role": "consultant"}
    created = client.post(
        "/api/v1/engagements",
        json={"name": "Step3", "client": "Gamma", "industry": "generic"},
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
                    "type": "custom-data-model-demo",
                    "label": "Data Model Demo",
                    "enabled": True,
                    "origin": "custom",
                    "sourceIndustry": None,
                }
            ],
            "autoLoadTemplates": True,
        },
        headers=headers,
    )
    assert cfg.status_code == 200, cfg.text

    init = client.post(
        f"/api/v1/ontology/{eng_id}/custom-data-model-demo/initialize",
        headers=headers,
    )
    assert init.status_code == 200, init.text
    body = init.json()
    assert body["initialized"] is True
    assert body["tripleCount"] >= 1

    graph = client.get(
        f"/api/v1/ontology/{eng_id}/custom-data-model-demo",
        headers=headers,
    )
    assert graph.status_code == 200
    classes = graph.json()["classes"]
    assert len(classes) >= 1
    assert any("Business concept" in (c.get("label") or "") for c in classes)
