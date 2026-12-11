"""Unit + integration tests for Step 6 (deterministic-first initiatives)."""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from alignment_router import (
    AlignmentReportModel,
    AlignmentStreamModel,
    AlignmentUnitModel,
    ScoreBreakdownModel,
    UnitEvidenceModel,
)
from initiative_draft import deterministic_initiatives, normalize_initiative_item
from llm import LlmUnavailable


def _unit(
    function_unit: str | None,
    score: int,
    gaps: list[str] | None = None,
    steps: list[str] | None = None,
) -> AlignmentUnitModel:
    return AlignmentUnitModel(
        function_unit=function_unit,
        approval_status="draft",
        goals=[],
        gaps=gaps or [],
        ambitions=[],
        org_ambitions={"revenue": [], "cost": [], "cx": [], "ttm": []},
        evidence=UnitEvidenceModel(
            step_count=len(steps or []),
            steps_with_systems=0,
            systems=[],
            ontology_classes=0,
            bpmn_linked_classes=0,
            goal_linked_classes=0,
            open_comments=0,
            comment_count=0,
            step_names=steps or [],
        ),
        score=score,
        score_breakdown=ScoreBreakdownModel(
            goals_defined=0,
            process_evidence=0,
            system_coverage=0,
            ontology_coverage=0,
            goal_traceability=0,
            feedback_clear=10,
        ),
    )


def _report(
    streams: list[tuple[str, list[AlignmentUnitModel]]],
) -> AlignmentReportModel:
    return AlignmentReportModel(
        engagement_id="eng-s6",
        generated_at="2026-11-22T00:00:00Z",
        streams=[
            AlignmentStreamModel(
                stream_type=stream_type,
                approval_status="draft",
                units=units,
            )
            for stream_type, units in streams
        ],
    )


def test_unit_deterministic_spans_custom_and_skips_healthy_scores() -> None:
    report = _report(
        [
            (
                "o2c",
                [
                    _unit(None, 90),
                    _unit("sales", 30, gaps=["Slow quote"], steps=["Quote"]),
                    _unit("finance", 80),
                ],
            ),
            (
                "custom-claims-intake",
                [
                    _unit(None, 95),
                    _unit("sales", 50, gaps=["Slow quote"], steps=["Intake"]),
                    _unit("finance", 20),
                ],
            ),
            (
                "p2p",
                [_unit(None, 92), _unit("finance", 15)],
            ),
        ]
    )
    drafts = deterministic_initiatives(report)
    sales = next(item for item in drafts if item["functionUnits"] == ["sales"])
    assert sales["streams"] == ["o2c", "custom-claims-intake"]
    assert sales["horizon"] == "now"
    assert "Slow quote" in sales["consolidates"]
    assert sales["streamLinks"][0]["stepNames"] == ["Quote"]
    finance = next(item for item in drafts if item["functionUnits"] == ["finance"])
    assert "o2c" not in finance["streams"]
    assert finance["streams"] == ["custom-claims-intake", "p2p"]
    assert all(item["functionUnits"] != [None] for item in drafts)
    assert not any(item["streams"] == ["o2c"] for item in drafts)
    labeled = deterministic_initiatives(
        report, {"custom-claims-intake": "Claims Intake"}
    )
    sales_labeled = next(item for item in labeled if item["functionUnits"] == ["sales"])
    assert "Claims Intake" in sales_labeled["narrative"]
    assert "custom-claims-intake" not in sales_labeled["narrative"]
    assert "custom-claims-intake" in sales_labeled["streams"]


def test_unit_normalize_drops_unknown_streams() -> None:
    allowed = {"o2c", "custom-claims-intake"}
    kept = normalize_initiative_item(
        {
            "name": "Shared spine",
            "narrative": "Spans both.",
            "streams": ["O2C", "BAD!", "custom-claims-intake"],
            "functionUnits": ["custom-member-desk"],
            "streamLinks": [
                {
                    "streamType": "O2C",
                    "role": "Billing",
                    "stepNames": ["Invoice"],
                    "classLabels": [],
                }
            ],
            "consolidates": [],
            "orgImpact": {"cost": "Lower rework"},
            "horizon": "later",
        },
        allowed,
    )
    assert kept is not None
    assert kept["streams"] == ["o2c", "custom-claims-intake"]
    assert kept["functionUnits"] == ["custom-member-desk"]
    assert {link["streamType"] for link in kept["streamLinks"]} == set(kept["streams"])
    assert (
        normalize_initiative_item(
            {"name": "One", "streams": ["o2c", "BAD!"], "streamLinks": []},
            allowed,
        )
        is None
    )


def test_unit_validate_stream_rejects_bad_id() -> None:
    from stream_ids import validate_stream_or_custom

    assert validate_stream_or_custom("custom-claims-intake") == "custom-claims-intake"
    with pytest.raises(HTTPException) as exc:
        validate_stream_or_custom("BAD!")
    assert exc.value.status_code == 400


def _client():
    from fastapi.testclient import TestClient

    from main import app

    return TestClient(app)


def _two_stream_engagement(client, headers) -> str:
    created = client.post(
        "/api/v1/engagements",
        json={"name": "Step6", "client": "Zeta", "industry": "generic"},
        headers=headers,
    )
    assert created.status_code == 200, created.text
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
                    "type": "custom-claims-intake",
                    "label": "Claims Intake",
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
    return eng_id


def test_step6_draft_falls_back_to_heuristic_and_keeps_custom(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _down(*_args, **_kwargs):
        raise LlmUnavailable("down")

    monkeypatch.setattr("agents_router.generate_json", _down)
    client = _client()
    headers = {"X-OTS-Role": "consultant"}
    eng_id = _two_stream_engagement(client, headers)

    drafted = client.post(
        f"/api/v1/agents/{eng_id}/draft-initiatives",
        headers=headers,
    )
    assert drafted.status_code == 200, drafted.text
    body = drafted.json()
    assert body["source"] == "heuristic"
    assert body["initiatives"]
    assert all(item["source"] == "heuristic" for item in body["initiatives"])
    assert any(
        "custom-claims-intake" in item["streams"] for item in body["initiatives"]
    )
    for item in body["initiatives"]:
        if "custom-claims-intake" in item["streams"]:
            assert "Claims Intake" in item["narrative"]
            assert "custom-claims-intake" not in item["narrative"]

    listed = client.get(
        f"/api/v1/solutions/{eng_id}/initiatives",
        headers=headers,
    )
    assert listed.status_code == 200
    assert len(listed.json()) == len(body["initiatives"])


def test_step6_one_stream_still_409() -> None:
    from db import get_session
    from db_models import ValueStreamRow
    from sqlmodel import select

    client = _client()
    headers = {"X-OTS-Role": "consultant"}
    created = client.post(
        "/api/v1/engagements",
        json={"name": "Step6one", "client": "Zeta", "industry": "generic"},
        headers=headers,
    )
    assert created.status_code == 200, created.text
    eng_id = created.json()["id"]
    # Create auto-loads every profile stream. Alignment counts baseline_loaded
    # rows, so leave a single loaded stream to prove the two-stream gate.
    with get_session() as session:
        rows = session.exec(
            select(ValueStreamRow).where(ValueStreamRow.engagement_id == eng_id)
        ).all()
        assert len(rows) >= 2
        for row in rows:
            row.baseline_loaded = row.type == "o2c"
            session.add(row)
        session.commit()
    drafted = client.post(
        f"/api/v1/agents/{eng_id}/draft-initiatives",
        headers=headers,
    )
    assert drafted.status_code == 409


def test_step6_empty_redraft_keeps_prior_drafts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _down(*_args, **_kwargs):
        raise LlmUnavailable("down")

    monkeypatch.setattr("agents_router.generate_json", _down)
    client = _client()
    headers = {"X-OTS-Role": "consultant"}
    eng_id = _two_stream_engagement(client, headers)
    first = client.post(
        f"/api/v1/agents/{eng_id}/draft-initiatives",
        headers=headers,
    )
    assert first.status_code == 200, first.text
    first_ids = {item["id"] for item in first.json()["initiatives"]}
    assert first_ids

    async def _high(_engagement_id: str) -> AlignmentReportModel:
        return _report(
            [
                ("o2c", [_unit(None, 90)]),
                ("custom-claims-intake", [_unit(None, 95)]),
            ]
        )

    monkeypatch.setattr("agents_router.build_alignment_report", _high)
    second = client.post(
        f"/api/v1/agents/{eng_id}/draft-initiatives",
        headers=headers,
    )
    assert second.status_code == 200, second.text
    assert second.json()["initiatives"] == []
    assert second.json()["source"] == "heuristic"
    listed = client.get(
        f"/api/v1/solutions/{eng_id}/initiatives",
        headers=headers,
    )
    assert {item["id"] for item in listed.json()} == first_ids


def test_step6_llm_rows_drop_bad_streams_and_keep_accepted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _llm(*_args, **_kwargs):
        return (
            {
                "initiatives": [
                    {
                        "name": "Shared spine",
                        "narrative": "AI add.",
                        "streams": ["O2C", "BAD!", "custom-claims-intake"],
                        "functionUnits": ["custom-member-desk"],
                        "streamLinks": [],
                        "consolidates": [],
                        "orgImpact": {
                            "revenue": "",
                            "cost": "Less rework",
                            "cx": "",
                            "ttm": "",
                        },
                        "horizon": "next",
                    }
                ]
            },
            "openrouter",
        )

    monkeypatch.setattr("agents_router.generate_json", _llm)
    client = _client()
    headers = {"X-OTS-Role": "consultant"}
    eng_id = _two_stream_engagement(client, headers)
    drafted = client.post(
        f"/api/v1/agents/{eng_id}/draft-initiatives",
        headers=headers,
    )
    assert drafted.status_code == 200, drafted.text
    body = drafted.json()
    assert body["source"] == "heuristic+openrouter"
    ai = next(item for item in body["initiatives"] if item["name"] == "Shared spine")
    assert ai["source"] == "openrouter"
    assert "BAD!" not in ai["streams"]
    assert ai["streams"] == ["o2c", "custom-claims-intake"]
    assert "custom-member-desk" in ai["functionUnits"]

    accepted_id = next(
        item["id"] for item in body["initiatives"] if item["source"] == "heuristic"
    )
    updated = client.post(
        f"/api/v1/solutions/{eng_id}/initiatives/{accepted_id}/status",
        json={"status": "accepted"},
        headers=headers,
    )
    assert updated.status_code == 200, updated.text

    again = client.post(
        f"/api/v1/agents/{eng_id}/draft-initiatives",
        headers=headers,
    )
    assert again.status_code == 200, again.text
    listed = client.get(
        f"/api/v1/solutions/{eng_id}/initiatives",
        headers=headers,
    )
    kept = next(item for item in listed.json() if item["id"] == accepted_id)
    assert kept["status"] == "accepted"


def _llm_initiative(name: str) -> dict:
    return {
        "name": name,
        "narrative": "AI add.",
        "streams": ["o2c", "custom-claims-intake"],
        "functionUnits": [],
        "streamLinks": [],
        "consolidates": [],
        "orgImpact": {"revenue": "", "cost": "", "cx": "", "ttm": ""},
        "horizon": "next",
    }


def test_step6_the_schema_and_prompt_share_one_upper_bound() -> None:
    """PB-131: "2-5 initiatives" was prose only; the schema now says it too."""
    import agents_router

    bound = agents_router.MAX_INITIATIVES
    schema = agents_router.INITIATIVES_SCHEMA["properties"]["initiatives"]
    assert schema["maxItems"] == bound
    assert "minItems" not in schema, "a floor would make the model invent initiatives"
    assert f"2-{bound} initiatives" in agents_router.INITIATIVES_SYSTEM_PROMPT


def test_step6_model_initiatives_are_cut_to_the_bound(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """OpenRouter enforces no schema, so the route keeps at most the bound."""
    import agents_router

    async def _seven(*_args, **_kwargs):
        return (
            {"initiatives": [_llm_initiative(f"Spine {i}") for i in range(7)]},
            "openrouter",
        )

    monkeypatch.setattr("agents_router.generate_json", _seven)
    client = _client()
    headers = {"X-OTS-Role": "consultant"}
    eng_id = _two_stream_engagement(client, headers)
    drafted = client.post(f"/api/v1/agents/{eng_id}/draft-initiatives", headers=headers)
    assert drafted.status_code == 200, drafted.text
    names = [
        item["name"]
        for item in drafted.json()["initiatives"]
        if item["source"] == "openrouter"
    ]
    assert names == [f"Spine {i}" for i in range(agents_router.MAX_INITIATIVES)]


def test_step6_a_failed_model_call_is_logged(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """PB-131: the fallback to deterministic candidates used to leave no trace."""
    import logging

    cause = "qwen3:4b at http://daemon: Unterminated string starting at char 31337"

    async def _down(*_args, **_kwargs):
        raise LlmUnavailable(cause)

    monkeypatch.setattr("agents_router.generate_json", _down)
    client = _client()
    headers = {"X-OTS-Role": "consultant"}
    eng_id = _two_stream_engagement(client, headers)
    with caplog.at_level(logging.WARNING, logger="agents_router"):
        drafted = client.post(
            f"/api/v1/agents/{eng_id}/draft-initiatives", headers=headers
        )
    assert drafted.status_code == 200, drafted.text
    assert drafted.json()["source"] == "heuristic"
    logged = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert any(cause in line and eng_id in line for line in logged), (
        f"the failure left no warning naming its cause: {logged}"
    )
