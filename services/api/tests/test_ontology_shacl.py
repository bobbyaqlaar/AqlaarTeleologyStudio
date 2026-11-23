from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from rdflib import Namespace

from audit import Actor
from models import UpdateClassRequest
import ontology_router
from services.ingest.shacl_validate import (
    build_class_candidate_graph,
    validate_graph_shacl,
)

OTS = Namespace("http://ots.local/ontology/")


def test_candidate_invalid_unit_has_violations() -> None:
    candidate = build_class_candidate_graph(
        uri=str(OTS.InvalidClass),
        label="Invalid class",
        function_unit="not_a_unit",
    )

    violations = validate_graph_shacl(candidate)

    assert violations


def test_candidate_valid_class_passes() -> None:
    candidate = build_class_candidate_graph(
        uri=str(OTS.ValidClass),
        label="Valid class",
        function_unit="sales",
    )

    assert validate_graph_shacl(candidate) == []


def test_update_class_invalid_function_unit_raises_422(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    actor = Actor(
        id="user-1",
        name="Alex Morgan",
        role="consultant",
        function_units=["sales"],
    )
    current_class = {
        "uri": str(OTS.Order),
        "label": "Order",
        "functionUnit": "sales",
    }
    update_mock = AsyncMock()

    monkeypatch.setattr(
        ontology_router,
        "_require_class_scope",
        AsyncMock(return_value=current_class),
    )
    monkeypatch.setattr(ontology_router.fuseki, "update_class", update_mock)

    with pytest.raises(HTTPException) as excinfo:
        asyncio.run(
            ontology_router.update_class(
                "eng-1",
                "o2c",
                UpdateClassRequest(
                    uri=str(OTS.Order),
                    functionUnit="not_a_unit",
                ),
                actor,
            )
        )

    assert excinfo.value.status_code == 422
    assert excinfo.value.detail["message"] == "SHACL validation failed"
    assert excinfo.value.detail["violations"]
    update_mock.assert_not_awaited()


def test_validate_stream_returns_violations(monkeypatch: pytest.MonkeyPatch) -> None:
    ensure_dataset_mock = AsyncMock()
    load_payload_mock = AsyncMock(
        return_value={
            "classes": [
                {
                    "uri": str(OTS.Order),
                    "label": "Order",
                    "functionUnit": "not_a_unit",
                }
            ],
            "edges": [],
        }
    )

    monkeypatch.setattr(ontology_router.fuseki, "ensure_dataset", ensure_dataset_mock)
    monkeypatch.setattr(ontology_router, "_load_ontology_payload", load_payload_mock)

    response = asyncio.run(
        ontology_router.validate_ontology_stream(
            "eng-1",
            "o2c",
        )
    )

    assert response.valid is False
    assert response.violations
    ensure_dataset_mock.assert_awaited_once()
