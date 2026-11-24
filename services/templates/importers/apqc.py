"""APQC PCF capability maps → template packs, re-parsed from ReferenceDocs.

Design: .agent-rfc/designs/template-component-model-s2.md

No ingest cache is read or written: the committed PCF Excel (cross-industry)
and PCF PDFs (industries, telecom) are parsed on every import with the existing
ingest parsers, and stream scopes come from the committed mapping YAMLs.
"""

from __future__ import annotations

import re
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from services.ingest.cli import APQC_XLSX, _load_stream_mappings
from services.ingest.industry_agent.discovery import discover
from services.ingest.models import Framework, ProcessElement, StreamMapping
from services.ingest.parsers import apqc_pdf, apqc_xlsx
from services.templates.catalog import pattern_iri
from services.templates.model import Component, Edge, Pack
from services.templates.tracing import set_attributes, template_span
from services.templates.validate import PackIssue, validate_pack

REPO = Path(__file__).resolve().parents[3]
REFERENCE_DIR = REPO / "ReferenceDocs"
MAPPING_DIR = REPO / "services" / "ingest" / "mapping"
# The one PCF the industry agent deliberately excludes (its telecom baselines
# are eTOM); the template packs use it because eTOM cannot be rebuilt from the
# committed MODA dump (PO decision 2026-09-15).
TELECOM_PCF_PDF = (
    REFERENCE_DIR / "Industries" / "[xxxxx]-163618_PCF_Telecom_Ver_5.0.2_2025.pdf"
)
TELECOM_MAPPING = MAPPING_DIR / "streams_telecom_pcf.yaml"

APQC_ATTRIBUTION = (
    "APQC's Process Classification Framework® (PCF) is an open standard developed "
    "by APQC, a nonprofit that promotes benchmarking and best practices worldwide."
)
APQC_LICENCE = (
    "APQC PCF licence: royalty-free use, modification and redistribution with the "
    "prescribed attribution. Some industry PCFs were co-developed with IBM under "
    "separate terms — verify this source's terms before publishing the pack."
)
CAPABILITY_MAX_LEVEL = 3  # levels 1–3 are capabilities; 4–5 are activities


class ImportFailure(Exception):
    def __init__(self, message: str, issues: list[PackIssue] | None = None) -> None:
        self.issues = issues or []
        detail = "; ".join(str(i) for i in self.issues[:10])
        more = f" (+{len(self.issues) - 10} more)" if len(self.issues) > 10 else ""
        super().__init__(f"{message}{': ' + detail + more if detail else ''}")


class ImportResult(BaseModel):
    pack: Pack
    # Visible, non-fatal repairs (e.g. a PDF row the parser missed): printed by
    # the CLI and asserted by tests, never swallowed.
    warnings: list[str] = Field(default_factory=list)


class ReferenceSource(BaseModel):
    model_config = ConfigDict(frozen=True)

    slug: str
    label: str
    path: Path
    kind: str  # "xlsx" | "pdf"
    pcf_version: str

    @property
    def pack_id(self) -> str:
        return f"apqc-{self.slug}"


_VERSION_PATTERNS = (
    re.compile(r"Version[ _](\d+)\.(\d+)(?:\.(\d+))?", re.I),
    re.compile(r"Ver[ _](\d+)\.(\d+)(?:\.(\d+))?", re.I),
    re.compile(r"_v(\d)(\d)(\d)_", re.I),
    re.compile(r"_(\d)(\d)(\d)_"),
)


def pcf_version(filename: str) -> str:
    """PCF version encoded in a reference file name, e.g. 'v722' → '7.2.2'."""
    for pattern in _VERSION_PATTERNS:
        match = pattern.search(filename)
        if match:
            return ".".join(part for part in match.groups() if part)
    raise ImportFailure(f"cannot read a PCF version from file name '{filename}'")


def reference_sources(reference_dir: Path = REFERENCE_DIR) -> list[ReferenceSource]:
    """generic (PCF Excel), the industries the agent discovers, and telecom."""
    generic_xlsx = reference_dir / APQC_XLSX.relative_to(REFERENCE_DIR)
    sources = [
        ReferenceSource(
            slug="generic",
            label="Cross-industry",
            path=generic_xlsx,
            kind="xlsx",
            pcf_version=pcf_version(generic_xlsx.name),
        )
    ]
    for pdf, slug, label in discover(reference_dir / "Industries"):
        sources.append(
            ReferenceSource(
                slug=slug,
                label=label,
                path=pdf,
                kind="pdf",
                pcf_version=pcf_version(pdf.name),
            )
        )
    telecom = reference_dir / TELECOM_PCF_PDF.relative_to(REFERENCE_DIR)
    sources.append(
        ReferenceSource(
            slug="telecom",
            label="Telecommunications",
            path=telecom,
            kind="pdf",
            pcf_version=pcf_version(telecom.name),
        )
    )
    return sources


def source_for(slug: str, reference_dir: Path = REFERENCE_DIR) -> ReferenceSource:
    for source in reference_sources(reference_dir):
        if source.slug == slug:
            return source
    known = ", ".join(s.slug for s in reference_sources(reference_dir))
    raise ImportFailure(
        f"no APQC reference source for industry '{slug}' (known: {known})"
    )


def parse_source(source: ReferenceSource) -> list[ProcessElement]:
    if not source.path.exists():
        raise ImportFailure(f"reference file missing: {source.path}")
    try:
        if source.kind == "xlsx":
            return apqc_xlsx.parse(source.path)
        return apqc_pdf.parse(source.path, source.slug)
    except Exception as exc:  # openpyxl / pdfplumber raise many types
        raise ImportFailure(
            f"cannot parse {source.path.name}: {type(exc).__name__}: {exc}"
        ) from exc


def mapping_path(slug: str) -> Path:
    if slug == "generic":
        return MAPPING_DIR / "streams.yaml"
    if slug == "telecom":
        return TELECOM_MAPPING
    return MAPPING_DIR / f"streams_{slug}.yaml"


def load_mappings(path: Path) -> dict[str, StreamMapping]:
    """The ingest stream-mapping loader, read from exactly `path`; any malformed
    file becomes an ImportFailure naming it."""
    if not path.exists():
        raise ImportFailure(f"stream mapping missing: {path}")
    try:
        return _load_stream_mappings(path=path)
    except Exception as exc:  # yaml.YAMLError, KeyError, pydantic.ValidationError, …
        raise ImportFailure(
            f"stream mapping {path.name} is malformed: {type(exc).__name__}: {exc}"
        ) from exc


def _element_id(slug: str, code: str) -> str:
    return f"apqc.{slug}.{code}"


def _root_code(prefix: str, codes: set[str]) -> str | None:
    """A prefix selects a subtree; its root element is the prefix itself, or
    'N.0' for a bare level-1 prefix 'N' (see industry_agent.mapping._to_prefix)."""
    for candidate in (prefix, f"{prefix}.0"):
        if candidate in codes:
            return candidate
    return None


def _nearest_ancestor(code: str, codes: set[str]) -> str | None:
    """Closest existing ancestor by dotted code: 13.4.3.1 → 13.4.3 → 13.4 → 13.0."""
    parts = code.split(".")
    while len(parts) > 1:
        parts = parts[:-1]
        for candidate in (
            ".".join(parts),
            f"{parts[0]}.0" if len(parts) == 1 else None,
        ):
            if candidate and candidate != code and candidate in codes:
                return candidate
    return None


def build_pack(
    source: ReferenceSource,
    elements: list[ProcessElement],
    mappings: dict[str, StreamMapping],
) -> ImportResult:
    slug = source.slug
    by_code = {e.id: e for e in elements}
    if len(by_code) != len(elements):
        seen: set[str] = set()
        dupes = sorted({e.id for e in elements if e.id in seen or seen.add(e.id)})
        raise ImportFailure(f"{source.path.name}: duplicate PCF codes {dupes[:10]}")

    components: list[Component] = []
    edges: list[Edge] = []
    warnings: list[str] = []
    for element in elements:
        pattern = "Capability" if element.level <= CAPABILITY_MAX_LEVEL else "Activity"
        pcf = f" (PCF ID {element.pcf_id})" if element.pcf_id else ""
        components.append(
            Component(
                id=_element_id(slug, element.id),
                pattern=pattern_iri(pattern),
                key=f"apqc:{slug}:{element.id}",
                label=element.name,
                definition=element.description or None,
                args={"level": element.level, "code": element.id},
                source_ref=f"APQC PCF v{source.pcf_version} {element.id}{pcf}",
            )
        )
        if element.parent_id is not None:
            parent = element.parent_id
            edge_source = None
            if parent not in by_code:
                repaired = _nearest_ancestor(element.id, set(by_code))
                if repaired is None:
                    raise ImportFailure(
                        f"{source.path.name}: element {element.id} names missing parent "
                        f"{parent} and has no existing ancestor"
                    )
                edge_source = (
                    f"PCF parent {parent} not found in parsed {source.path.name}; "
                    f"attached to nearest ancestor {repaired}"
                )
                warnings.append(f"{element.id} '{element.name}': {edge_source}")
                parent = repaired
            edges.append(
                Edge(
                    id=f"apqc.{slug}.partof.{element.id}",
                    pattern=pattern_iri("PartOf"),
                    from_id=_element_id(slug, element.id),
                    to_id=_element_id(slug, parent),
                    args={"sequence": element.order},
                    source_ref=edge_source,
                )
            )

    for stream_key, mapping in mappings.items():
        stream_id = f"apqc.{slug}.stream.{stream_key}"
        components.append(
            Component(
                id=stream_id,
                pattern=pattern_iri("ValueStream"),
                key=f"apqc:{slug}:stream:{stream_key}",
                label=mapping.label,
                source_ref=mapping_path(slug).relative_to(REPO).as_posix(),
            )
        )
        for index, subtree in enumerate(mapping.subtrees):
            if (
                subtree.framework not in (Framework.APQC, Framework.APQC_INDUSTRY)
                or not subtree.prefix
            ):
                raise ImportFailure(
                    f"{stream_key}: subtree {index} is not an APQC prefix subtree ({subtree.framework.value})"
                )
            root = _root_code(subtree.prefix, set(by_code))
            if root is None:
                raise ImportFailure(
                    f"{stream_key}: prefix '{subtree.prefix}' matches no element in {source.path.name}"
                )
            edges.append(
                Edge(
                    id=f"apqc.{slug}.includes.{stream_key}.{index}",
                    pattern=pattern_iri("Includes"),
                    from_id=stream_id,
                    to_id=_element_id(slug, root),
                    args={
                        "sequence": index,
                        "functionUnit": subtree.function_unit,
                        "maxLevel": subtree.max_level,
                    },
                )
            )

    pack = Pack(
        id=source.pack_id,
        name=f"APQC PCF — {source.label}",
        layer="core" if slug == "generic" else "industry",
        status="draft",
        source=f"APQC Process Classification Framework — {source.path.name}",
        source_version=source.pcf_version,
        licence=APQC_LICENCE,
        attribution=APQC_ATTRIBUTION,
        components=components,
        edges=edges,
    )
    issues = validate_pack(pack)
    if issues:
        raise ImportFailure(f"pack {pack.id} is invalid", issues)
    return ImportResult(pack=pack, warnings=warnings)


def _mapping_file_is_draft(path: Path) -> bool:
    """True when the mapping file still carries the agent draft marker.

    The marker lives in services.ingest.industry_agent.agent. Importing it
    here keeps one spelling. A licence note is not this check.
    """
    from services.ingest.industry_agent.agent import AGENT_DRAFT_MARKER

    return AGENT_DRAFT_MARKER in path.read_text(encoding="utf-8")


def import_source(source: ReferenceSource) -> ImportResult:
    path = mapping_path(source.slug)
    with template_span(
        "import_apqc",
        role="template-importer",
        slug=source.slug,
        pcf_version=source.pcf_version,
        source_file=source.path.name,
    ) as span:
        built = build_pack(source, parse_source(source), load_mappings(path))
        pack = built.pack.model_copy(
            update={"mapping_draft": _mapping_file_is_draft(path)}
        )
        set_attributes(
            span,
            pack_id=pack.id,
            components=len(pack.components),
            edges=len(pack.edges),
            warnings=len(built.warnings),
        )
        return ImportResult(pack=pack, warnings=built.warnings)
