"""Refresh curated Schema.org + Dublin Core SKOS thesauri from published dumps.

Operator / CI only — never called from the workshop API hot path.
Allowlist is fixed to match workshop seed vocabulary design.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Any

import httpx

logger = logging.getLogger(__name__)

REPO = Path(__file__).resolve().parents[3]
THESAURUS = REPO / "data" / "thesaurus"
MANIFEST_PATH = THESAURUS / ".seed_manifest.json"

SCHEMA_JSONLD_URL = (
    "https://schema.org/version/latest/schemaorg-current-https.jsonld"
)
# DCMI Terms as Turtle (stable public URL)
DCMI_TERMS_URL = "https://www.dublincore.org/specifications/dublin-core/dcmi-terms/dublin_core_terms.ttl"

SCHEMA_ALLOWLIST: list[tuple[str, str]] = [
    ("Organization", "Organization"),
    ("Person", "Person"),
    ("Product", "Product"),
    ("SoftwareApplication", "Software Application"),
    ("Order", "Order"),
]

DC_ALLOWLIST: list[tuple[str, str, str]] = [
    ("Agent", "Agent", "Agent"),
    ("BibliographicResource", "Document", "BibliographicResource"),
    ("creator", "Creator", "creator"),
    ("subject", "Subject", "subject"),
    ("created", "Date Created", "created"),
]

TIMEOUT = 60.0


def emit_schema_ttl(labels: dict[str, str]) -> str:
    lines = [
        "@prefix schema: <https://schema.org/> .",
        "@prefix skos:   <http://www.w3.org/2004/02/skos/core#> .",
        "@prefix thes:   <http://ots.local/thesaurus/> .",
        "",
        "thes:schema a skos:ConceptScheme ;",
        '    skos:prefLabel "Schema.org core"@en .',
        "",
    ]
    for local_name, _default in SCHEMA_ALLOWLIST:
        label = labels.get(local_name, local_name)
        lines.extend(
            [
                f"<http://ots.local/thesaurus/schema/{local_name}> a skos:Concept ;",
                "    skos:inScheme thes:schema ;",
                f'    skos:prefLabel "{_escape(label)}"@en ;',
                f"    skos:exactMatch schema:{local_name} .",
                "",
            ]
        )
    return "\n".join(lines)


def emit_dc_ttl(labels: dict[str, str]) -> str:
    lines = [
        "@prefix dcterms: <http://purl.org/dc/terms/> .",
        "@prefix skos:    <http://www.w3.org/2004/02/skos/core#> .",
        "@prefix thes:    <http://ots.local/thesaurus/> .",
        "",
        "thes:dc a skos:ConceptScheme ;",
        '    skos:prefLabel "Dublin Core terms"@en .',
        "",
    ]
    for local_slug, default_label, dcterms_name in DC_ALLOWLIST:
        label = labels.get(local_slug, default_label)
        lines.extend(
            [
                f"<http://ots.local/thesaurus/dc/{local_slug}> a skos:Concept ;",
                "    skos:inScheme thes:dc ;",
                f'    skos:prefLabel "{_escape(label)}"@en ;',
                f"    skos:exactMatch dcterms:{dcterms_name} .",
                "",
            ]
        )
    return "\n".join(lines)


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _load_manifest() -> dict[str, Any]:
    if MANIFEST_PATH.exists():
        try:
            return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def _save_manifest(manifest: dict[str, Any]) -> None:
    THESAURUS.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(path)


def _fetch_text(url: str) -> str:
    with httpx.Client(timeout=TIMEOUT, follow_redirects=True) as client:
        response = client.get(url)
        response.raise_for_status()
        return response.text


def _schema_labels_from_jsonld(body: str) -> dict[str, str]:
    """Pull rdfs:label / schema:name for allowlisted types; fallback to type name."""
    labels = {name: default for name, default in SCHEMA_ALLOWLIST}
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        logger.warning("Schema.org body is not JSON; using default labels")
        return labels

    graph = data.get("@graph", data if isinstance(data, list) else [data])
    wanted = {name for name, _ in SCHEMA_ALLOWLIST}
    for node in graph:
        if not isinstance(node, dict):
            continue
        node_id = node.get("@id") or node.get("id") or ""
        if not isinstance(node_id, str):
            continue
        local = node_id.rsplit("/", 1)[-1]
        if local not in wanted:
            continue
        label = node.get("rdfs:label") or node.get("schema:name") or node.get("name")
        if isinstance(label, dict):
            label = label.get("@value") or label.get("value")
        if isinstance(label, list) and label:
            first = label[0]
            label = (
                first.get("@value")
                if isinstance(first, dict)
                else first
            )
        if isinstance(label, str) and label.strip():
            labels[local] = label.strip()
    return labels


def _dc_labels_from_ttl(body: str) -> dict[str, str]:
    """Best-effort prefLabel from DCMI turtle; fallbacks from allowlist."""
    labels = {slug: default for slug, default, _ in DC_ALLOWLIST}
    for slug, default, dcterms_name in DC_ALLOWLIST:
        # Match dcterms:Name a rdf:Property / rdfs:Class with nearby rdfs:label
        pattern = rf"dcterms:{re.escape(dcterms_name)}\b[^\.]*?rdfs:label\s+\"([^\"]+)\""
        match = re.search(pattern, body, flags=re.DOTALL)
        if match:
            labels[slug] = match.group(1)
        else:
            labels[slug] = default
    return labels


def check_seeds() -> list[dict[str, str]]:
    """Return per-source status: current | changed | missing-output | error."""
    report: list[dict[str, str]] = []
    manifest = _load_manifest()
    schema_path = THESAURUS / "schema.ttl"
    dc_path = THESAURUS / "dc.ttl"

    try:
        schema_body = _fetch_text(SCHEMA_JSONLD_URL)
        schema_hash = _sha256(schema_body)
        prior = manifest.get("schema", {})
        if not schema_path.exists() or not dc_path.exists():
            status = "missing-output"
        elif prior.get("sourceHash") == schema_hash and prior.get("dcSourceHash"):
            # Also compare dc hash below
            status = "current"
        else:
            status = "changed" if prior else "new"
        report.append(
            {
                "source": "schema.org",
                "status": status,
                "url": SCHEMA_JSONLD_URL,
            }
        )
    except httpx.HTTPError as exc:
        report.append(
            {"source": "schema.org", "status": "error", "detail": str(exc)}
        )

    try:
        dc_body = _fetch_text(DCMI_TERMS_URL)
        dc_hash = _sha256(dc_body)
        prior = manifest.get("schema", {})
        if not schema_path.exists() or not dc_path.exists():
            dc_status = "missing-output"
        elif prior.get("dcSourceHash") == dc_hash:
            dc_status = "current"
        else:
            dc_status = "changed" if prior.get("dcSourceHash") else "new"
        # If schema already missing-output, keep that signal dominant for CLI
        report.append(
            {"source": "dcmi-terms", "status": dc_status, "url": DCMI_TERMS_URL}
        )
    except httpx.HTTPError as exc:
        report.append(
            {"source": "dcmi-terms", "status": "error", "detail": str(exc)}
        )

    return report


def sync_seeds(*, force: bool = False) -> dict[str, Any]:
    """Fetch dumps, emit allowlisted SKOS TTL, update manifest."""
    schema_body = _fetch_text(SCHEMA_JSONLD_URL)
    dc_body = _fetch_text(DCMI_TERMS_URL)
    schema_hash = _sha256(schema_body)
    dc_hash = _sha256(dc_body)

    manifest = _load_manifest()
    prior = manifest.get("schema", {})
    outputs_exist = (THESAURUS / "schema.ttl").exists() and (THESAURUS / "dc.ttl").exists()
    if (
        not force
        and outputs_exist
        and prior.get("sourceHash") == schema_hash
        and prior.get("dcSourceHash") == dc_hash
    ):
        return {"status": "unchanged", "schemaHash": schema_hash, "dcHash": dc_hash}

    schema_labels = _schema_labels_from_jsonld(schema_body)
    dc_labels = _dc_labels_from_ttl(dc_body)
    schema_ttl = emit_schema_ttl(schema_labels)
    dc_ttl = emit_dc_ttl(dc_labels)

    _atomic_write(THESAURUS / "schema.ttl", schema_ttl)
    _atomic_write(THESAURUS / "dc.ttl", dc_ttl)

    from datetime import datetime, timezone

    manifest["schema"] = {
        "sourceUrl": SCHEMA_JSONLD_URL,
        "sourceHash": schema_hash,
        "dcSourceUrl": DCMI_TERMS_URL,
        "dcSourceHash": dc_hash,
        "updatedAt": datetime.now(timezone.utc).isoformat(),
    }
    _save_manifest(manifest)
    return {"status": "synced", "schemaHash": schema_hash, "dcHash": dc_hash}
