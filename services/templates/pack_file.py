"""JSON pack files ↔ Pack model (fixtures and the ots-templates CLI).

In a file, `pattern` may be the short catalog name ("Activity") or the full
pattern IRI; it is always read into the full IRI and written back short.
Unknown fields are rejected so a typo cannot silently drop data.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from services.templates import catalog
from services.templates.model import Attribute, Axiom, Component, Edge, Pack

_PACK_FIELDS = {
    "id",
    "name",
    "layer",
    "version",
    "status",
    "source",
    "sourceVersion",
    "licence",
    "licenceVerifiedAt",
    "mappingDraft",
    "attribution",
    "dependencies",
    "components",
    "attributes",
    "edges",
    "axioms",
}
_COMPONENT_FIELDS = {"id", "pattern", "key", "label", "definition", "args", "sourceRef"}
_ATTRIBUTE_FIELDS = {
    "id",
    "componentId",
    "key",
    "label",
    "datatype",
    "definition",
    "unit",
    "isKey",
    "minCardinality",
    "maxCardinality",
}
_EDGE_FIELDS = {"id", "pattern", "from", "to", "label", "args", "sourceRef"}
_AXIOM_FIELDS = {
    "id",
    "form",
    "anchorId",
    "pattern",
    "args",
    "turtle",
    "plainLanguage",
    "status",
    "sourceRef",
}


class PackFileError(ValueError):
    pass


def _full_pattern(value: str | None) -> str | None:
    if value is None:
        return None
    return value if value.startswith("http") else catalog.pattern_iri(value)


def _short_pattern(value: str | None) -> str | None:
    if value is None:
        return None
    return catalog.pattern_name(value) or value


def _xsd(value: str) -> str:
    """Short or prefixed xsd name → full IRI. Empty stays empty (validate reports it)."""
    if not value or value.startswith("http"):
        return value
    return f"{catalog.XSD}{value.removeprefix('xsd:')}"


def _version(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise PackFileError(f"version must be a positive integer, got {value!r}")
    return value


def _optional_text(data: dict[str, Any], key: str) -> str | None:
    if key not in data or data[key] is None:
        return None
    value = data[key]
    if not isinstance(value, str):
        raise PackFileError(f"{key} must be a string, got {value!r}")
    return value


def _optional_bool(data: dict[str, Any], key: str) -> bool:
    value = data.get(key, False)
    if not isinstance(value, bool):
        raise PackFileError(f"{key} must be a boolean, got {value!r}")
    return value


def _check_fields(kind: str, data: dict[str, Any], allowed: set[str]) -> None:
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise PackFileError(f"{kind} {data.get('id', '?')}: unknown field(s) {unknown}")


def _check_shapes(data: Any) -> None:
    """Reject wrong JSON types up front, so a malformed file is a PackFileError,
    never an AttributeError deep inside model construction."""
    if not isinstance(data, dict):
        raise PackFileError("pack must be a JSON object")
    lists = {
        "dependencies": str,
        "components": dict,
        "attributes": dict,
        "edges": dict,
        "axioms": dict,
    }
    for name, item_type in lists.items():
        value = data.get(name, [])
        if not isinstance(value, list) or not all(
            isinstance(item, item_type) for item in value
        ):
            raise PackFileError(f"'{name}' must be a list of {item_type.__name__}")
    for name in ("components", "edges", "axioms"):
        for item in data.get(name, []):
            if not isinstance(item.get("args", {}), dict):
                raise PackFileError(
                    f"{name} {item.get('id', '?')}: 'args' must be an object"
                )


def pack_from_dict(data: dict[str, Any]) -> Pack:
    _check_shapes(data)
    _check_fields("pack", data, _PACK_FIELDS)
    for item in data.get("components", []):
        _check_fields("component", item, _COMPONENT_FIELDS)
    for item in data.get("attributes", []):
        _check_fields("attribute", item, _ATTRIBUTE_FIELDS)
    for item in data.get("edges", []):
        _check_fields("edge", item, _EDGE_FIELDS)
    for item in data.get("axioms", []):
        _check_fields("axiom", item, _AXIOM_FIELDS)
    return Pack(
        id=data.get("id", ""),
        name=data.get("name", ""),
        layer=data.get("layer", ""),
        version=_version(data.get("version", 1)),
        status=data.get("status", "draft"),
        source=data.get("source"),
        source_version=data.get("sourceVersion"),
        licence=data.get("licence"),
        licence_verified_at=_optional_text(data, "licenceVerifiedAt"),
        mapping_draft=_optional_bool(data, "mappingDraft"),
        attribution=data.get("attribution"),
        dependencies=list(data.get("dependencies", [])),
        components=[
            Component(
                id=c.get("id", ""),
                pattern=_full_pattern(c.get("pattern")) or "",
                key=c.get("key", ""),
                label=c.get("label", ""),
                definition=c.get("definition"),
                args=dict(c.get("args", {})),
                source_ref=c.get("sourceRef"),
            )
            for c in data.get("components", [])
        ],
        attributes=[
            Attribute(
                id=a.get("id", ""),
                component_id=a.get("componentId", ""),
                key=a.get("key", ""),
                label=a.get("label", ""),
                datatype=_xsd(a.get("datatype", "")),
                definition=a.get("definition"),
                unit=a.get("unit"),
                is_key=bool(a.get("isKey", False)),
                min_cardinality=a.get("minCardinality"),
                max_cardinality=a.get("maxCardinality"),
            )
            for a in data.get("attributes", [])
        ],
        edges=[
            Edge(
                id=e.get("id", ""),
                pattern=_full_pattern(e.get("pattern")) or "",
                from_id=e.get("from", ""),
                to_id=e.get("to", ""),
                label=e.get("label"),
                args=dict(e.get("args", {})),
                source_ref=e.get("sourceRef"),
            )
            for e in data.get("edges", [])
        ],
        axioms=[
            Axiom(
                id=x.get("id", ""),
                form=x.get("form", ""),
                anchor_id=x.get("anchorId"),
                pattern=_full_pattern(x.get("pattern")),
                args=dict(x.get("args", {})),
                turtle=x.get("turtle"),
                plain_language=x.get("plainLanguage"),
                status=x.get("status", "active"),
                source_ref=x.get("sourceRef"),
            )
            for x in data.get("axioms", [])
        ],
    )


def _prune(item: dict[str, Any]) -> dict[str, Any]:
    # Identity checks: `0 in (False,)` is True in Python, and a cardinality of 0
    # must survive.
    return {
        k: v
        for k, v in item.items()
        if not (v is None or v is False or (isinstance(v, (dict, list)) and not v))
    }


def pack_to_dict(pack: Pack) -> dict[str, Any]:
    """Canonical dict: stable key order, empty fields omitted, sorted by id."""
    return _prune(
        {
            "id": pack.id,
            "name": pack.name,
            "layer": pack.layer,
            "version": pack.version,
            "status": pack.status,
            "source": pack.source,
            "sourceVersion": pack.source_version,
            "licence": pack.licence,
            "licenceVerifiedAt": pack.licence_verified_at,
            "mappingDraft": pack.mapping_draft,
            "attribution": pack.attribution,
            "dependencies": sorted(pack.dependencies),
            "components": [
                _prune(
                    {
                        "id": c.id,
                        "pattern": _short_pattern(c.pattern),
                        "key": c.key,
                        "label": c.label,
                        "definition": c.definition,
                        "args": dict(sorted(c.args.items())),
                        "sourceRef": c.source_ref,
                    }
                )
                for c in sorted(pack.components, key=lambda c: c.id)
            ],
            "attributes": [
                _prune(
                    {
                        "id": a.id,
                        "componentId": a.component_id,
                        "key": a.key,
                        "label": a.label,
                        "datatype": a.datatype.removeprefix(catalog.XSD),
                        "definition": a.definition,
                        "unit": a.unit,
                        "isKey": a.is_key,
                        "minCardinality": a.min_cardinality,
                        "maxCardinality": a.max_cardinality,
                    }
                )
                for a in sorted(pack.attributes, key=lambda a: a.id)
            ],
            "edges": [
                _prune(
                    {
                        "id": e.id,
                        "pattern": _short_pattern(e.pattern),
                        "from": e.from_id,
                        "to": e.to_id,
                        "label": e.label,
                        "args": dict(sorted(e.args.items())),
                        "sourceRef": e.source_ref,
                    }
                )
                for e in sorted(pack.edges, key=lambda e: e.id)
            ],
            "axioms": [
                _prune(
                    {
                        "id": x.id,
                        "form": x.form,
                        "anchorId": x.anchor_id,
                        "pattern": _short_pattern(x.pattern),
                        "args": dict(sorted(x.args.items())),
                        "turtle": x.turtle,
                        "plainLanguage": x.plain_language,
                        "status": x.status,
                        "sourceRef": x.source_ref,
                    }
                )
                for x in sorted(pack.axioms, key=lambda x: x.id)
            ],
        }
    )


def content_json(pack: Pack) -> str:
    """Canonical JSON of the pack's content — hashing input.

    Excludes `version` (bookkeeping) and axiom `plainLanguage` (derived from the
    axiom by the store), so re-saving a loaded pack is not mistaken for a change.
    """
    data = pack_to_dict(pack)
    data.pop("version", None)
    for axiom in data.get("axioms", []):
        axiom.pop("plainLanguage", None)
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def read_pack(path: str | Path) -> Pack:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise PackFileError(f"{path}: not valid JSON ({exc})") from exc
    return pack_from_dict(data)


def write_pack(pack: Pack, path: str | Path) -> None:
    Path(path).write_text(
        json.dumps(pack_to_dict(pack), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
