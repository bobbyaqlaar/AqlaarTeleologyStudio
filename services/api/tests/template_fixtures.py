"""Shared template-model test fixtures: the mini P2P pack and its golden file.

One home for loading and reshaping the fixture, so the projection and store
tests cannot drift apart.
"""

from __future__ import annotations

import json
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "templates"
PACK_FILE = FIXTURES / "mini-p2p.json"
GOLDEN_FILE = FIXTURES / "mini-p2p.expected.ttl"

_ENTITY_EDGE_PATTERNS = ("Relationship", "SubtypeOf")


def mini_raw(pack_id: str | None = None) -> dict:
    """The mini P2P pack as a dict. With `pack_id`, the pack and every element
    id are prefixed with `<pack_id>-` (element ids are global in the store)."""
    raw = json.loads(PACK_FILE.read_text(encoding="utf-8"))
    if pack_id is None:
        return raw
    prefix = f"{pack_id}-"
    raw["id"] = pack_id
    for component in raw["components"]:
        component["id"] = prefix + component["id"]
    for attribute in raw["attributes"]:
        attribute["id"] = prefix + attribute["id"]
        attribute["componentId"] = prefix + attribute["componentId"]
    for edge in raw["edges"]:
        edge["id"], edge["from"], edge["to"] = (
            prefix + edge["id"],
            prefix + edge["from"],
            prefix + edge["to"],
        )
    for axiom in raw["axioms"]:
        axiom["id"] = prefix + axiom["id"]
        if axiom.get("anchorId"):
            axiom["anchorId"] = prefix + axiom["anchorId"]
        for arg in axiom.get("args", {}).values():
            arg["ref"] = prefix + arg["ref"]
        if axiom.get("turtle"):
            axiom["turtle"] = axiom["turtle"].replace("{{ref:", "{{ref:" + prefix)
    return raw


def split_entities_and_flows(
    raw: dict, entities_id: str, flows_id: str
) -> tuple[dict, dict]:
    """Split a mini pack into an entity pack and a flow pack that depends on it."""
    entities = {
        "id": entities_id,
        "name": "Entities",
        "layer": "core",
        "components": [c for c in raw["components"] if c["pattern"] == "EntityType"],
        "attributes": raw["attributes"],
        "edges": [e for e in raw["edges"] if e["pattern"] in _ENTITY_EDGE_PATTERNS],
    }
    flows = {
        "id": flows_id,
        "name": "Flows",
        "layer": "binding",
        "dependencies": [entities_id],
        "components": [c for c in raw["components"] if c["pattern"] != "EntityType"],
        "edges": [e for e in raw["edges"] if e["pattern"] not in _ENTITY_EDGE_PATTERNS],
        "axioms": raw["axioms"],
    }
    return entities, flows


_MEMORY_EXPORTER = None


def captured_spans():  # noqa: ANN201 — InMemorySpanExporter
    """An in-memory exporter attached ONCE to the SDK provider that the template
    CLI installs (OTel's global provider is one-shot per process)."""
    global _MEMORY_EXPORTER
    if _MEMORY_EXPORTER is None:
        from opentelemetry import trace
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import SimpleSpanProcessor
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
            InMemorySpanExporter,
        )

        from services.templates.tracing import configure_cli_tracing

        configure_cli_tracing()
        provider = trace.get_tracer_provider()
        assert isinstance(provider, TracerProvider), provider
        _MEMORY_EXPORTER = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(_MEMORY_EXPORTER))
    return _MEMORY_EXPORTER


def spans_named(exporter, name: str) -> list:  # noqa: ANN001
    return [s for s in exporter.get_finished_spans() if s.name == name]
