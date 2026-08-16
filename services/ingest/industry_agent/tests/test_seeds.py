from __future__ import annotations

from services.ingest.industry_agent.seeds import (
    SCHEMA_ALLOWLIST,
    emit_dc_ttl,
    emit_schema_ttl,
)


def test_emit_schema_ttl_contains_order() -> None:
    labels = {name: default for name, default in SCHEMA_ALLOWLIST}
    ttl = emit_schema_ttl(labels)
    assert "schema:Order" in ttl
    assert "skos:exactMatch" in ttl
    assert "thes:schema" in ttl


def test_emit_dc_ttl_contains_document() -> None:
    ttl = emit_dc_ttl({})
    assert "dcterms:BibliographicResource" in ttl
    assert "Document" in ttl
    assert "thes:dc" in ttl
