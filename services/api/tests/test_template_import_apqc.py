"""S2: APQC capability maps re-parsed from ReferenceDocs into template packs.

The contract is the committed baseline TTL: every stream of generic and every
industry PCF must carry exactly today's (label, function unit) content.
Each reference file is parsed once per module.
"""

from __future__ import annotations

import hashlib
import shutil
from functools import lru_cache
from pathlib import Path

import pytest
from typer.testing import CliRunner

from services.ingest.industry_agent.agent import AGENT_DRAFT_MARKER
from services.ingest.industry_agent.discovery import discover
from services.ingest.models import ProcessElement, StreamMapping
from services.templates import catalog
from services.templates.cli import app
from services.templates.importers.apqc import (
    REFERENCE_DIR,
    ImportFailure,
    ImportResult,
    ReferenceSource,
    build_pack,
    import_source,
    load_mappings,
    mapping_path,
    parse_source,
    pcf_version,
    reference_sources,
    source_for,
)
from services.templates.importers.baseline_check import BASELINES_DIR, compare_pack
from services.templates.model import Component, Pack
from services.templates.projector import project
from services.templates.scope import resolve_stream, value_streams
from services.templates.validate import validate_pack

INDUSTRY_SLUGS = sorted(slug for _, slug, _ in discover(REFERENCE_DIR / "Industries"))


@lru_cache(maxsize=None)
def _imported(slug: str) -> ImportResult:
    return import_source(source_for(slug))


def test_reference_sources_are_generic_the_discovered_industries_and_telecom() -> None:
    slugs = [s.slug for s in reference_sources()]
    assert slugs[0] == "generic" and slugs[-1] == "telecom"
    assert sorted(slugs[1:-1]) == INDUSTRY_SLUGS
    assert len(INDUSTRY_SLUGS) == 11
    for source in reference_sources():
        assert source.path.exists(), source.path


@pytest.mark.parametrize(
    ("name", "version"),
    [
        (
            "K016808_APQC Process Classification Framework (PCF) - Cross-Industry - Excel Version 8.0.xlsx",
            "8.0",
        ),
        ("Utilities Process_v722_March_2025.pdf", "7.2.2"),
        ("K07155_Health Insurance Payor_721_021319_April 2023.pdf", "7.2.1"),
        ("[xxxxx]-163618_PCF_Telecom_Ver_5.0.2_2025.pdf", "5.0.2"),
    ],
)
def test_pcf_version_is_read_from_the_file_name(name: str, version: str) -> None:
    assert pcf_version(name) == version


def test_unreadable_version_fails_loudly() -> None:
    with pytest.raises(ImportFailure):
        pcf_version("some_pcf.pdf")


def test_generic_pack_is_a_hierarchy_without_a_fake_flow() -> None:
    result = _imported("generic")
    pack = result.pack
    assert validate_pack(pack) == []
    assert result.warnings == []
    assert (pack.id, pack.layer, pack.status) == ("apqc-generic", "core", "draft")
    assert pack.licence_verified_at is None
    assert pack.mapping_draft is False
    assert "APQC's Process Classification Framework" in (pack.attribution or "")

    names = {catalog.pattern_name(c.pattern) for c in pack.components}
    assert names == {"Capability", "Activity", "ValueStream"}
    edge_names = {catalog.pattern_name(e.pattern) for e in pack.edges}
    assert edge_names == {"PartOf", "Includes"}  # no Next / Decision from PCF order

    elements = [
        c for c in pack.components if catalog.pattern_name(c.pattern) != "ValueStream"
    ]
    assert len(elements) == 2017 and len(value_streams(pack)) == 5
    part_of_from = [
        e.from_id for e in pack.edges if catalog.pattern_name(e.pattern) == "PartOf"
    ]
    assert len(part_of_from) == len(set(part_of_from))  # at most one parent each
    top_level = {c.id for c in elements if c.args["level"] == 1}
    assert set(part_of_from) == {c.id for c in elements} - top_level

    task = next(c for c in elements if c.args["code"] == "4.1.1.1")
    assert task.id == "apqc.generic.4.1.1.1"
    assert task.key == "apqc:generic:4.1.1.1"
    assert catalog.pattern_name(task.pattern) == "Activity"
    assert task.source_ref == "APQC PCF v8.0 4.1.1.1 (PCF ID 10229)"
    assert (
        catalog.pattern_name(
            next(c for c in elements if c.args["code"] == "4.1.1").pattern
        )
        == "Capability"
    )


@pytest.mark.parametrize("slug", ["generic", *INDUSTRY_SLUGS])
def test_every_stream_matches_the_committed_baseline(slug: str) -> None:
    comparisons = compare_pack(_imported(slug).pack, slug)
    assert [c.stream for c in comparisons] == ["c2m", "h2r", "o2c", "p2p", "t2r"]
    assert all(c.status == "equal" for c in comparisons), [
        c.line() for c in comparisons
    ]


def test_orphan_rows_are_attached_to_the_nearest_ancestor_visibly(
    tmp_path: Path,
) -> None:
    """Requirement: a PCF row whose parent the parser missed keeps its place in
    the hierarchy under its nearest existing ancestor, and the repair is visible
    (warning + edge sourceRef) — never silent, never a dropped element."""
    elements = [
        _el("1.0", 1, None),
        _el("1.1", 2, "1.0"),
        _el("1.1.2.1", 4, "1.1.2"),  # its parent 1.1.2 is missing
    ]
    result = build_pack(_synthetic_source(tmp_path), elements, _mapping("1"))
    edge = next(e for e in result.pack.edges if e.id == "apqc.synthetic.partof.1.1.2.1")
    assert edge.to_id == "apqc.synthetic.1.1"
    assert edge.source_ref and "PCF parent 1.1.2 not found" in edge.source_ref
    assert len(result.warnings) == 1 and "1.1.2.1" in result.warnings[0]


def test_telecom_uses_the_apqc_pcf_with_a_draft_mapping_and_is_never_a_silent_pass() -> (
    None
):
    result = _imported("telecom")
    assert validate_pack(result.pack) == []
    assert result.pack.source_version == "5.0.2"
    assert AGENT_DRAFT_MARKER in mapping_path("telecom").read_text(encoding="utf-8")
    assert result.pack.status == "draft"
    assert result.pack.licence_verified_at is None
    assert result.pack.mapping_draft is True
    statuses = {c.status for c in compare_pack(result.pack, "telecom")}
    assert statuses == {"not_comparable"}


def _synthetic_source(tmp_path: Path) -> ReferenceSource:
    return ReferenceSource(
        slug="synthetic",
        label="Synthetic",
        path=tmp_path / "synthetic.xlsx",
        kind="xlsx",
        pcf_version="1.0",
    )


def _el(code: str, level: int, parent: str | None, order: int = 0) -> ProcessElement:
    return ProcessElement(
        id=code,
        framework="apqc",
        level=level,
        name=f"Element {code}",
        parent_id=parent,
        order=order,
    )


def _mapping(
    prefix: str, unit: str = "finance", max_level: int = 3
) -> dict[str, StreamMapping]:
    return {
        "p2p": StreamMapping(
            stream="p2p",
            label="Procure to Pay",
            subtrees=[
                {
                    "framework": "apqc",
                    "prefix": prefix,
                    "function_unit": unit,
                    "max_level": max_level,
                }
            ],
        )
    }


def test_malformed_mapping_is_an_import_failure_naming_the_file(tmp_path: Path) -> None:
    broken = tmp_path / "streams_broken.yaml"
    broken.write_text("p2p:\n  subtrees: []\n", encoding="utf-8")  # no label
    with pytest.raises(ImportFailure, match="streams_broken.yaml is malformed"):
        load_mappings(broken)
    with pytest.raises(ImportFailure, match="stream mapping missing"):
        load_mappings(tmp_path / "absent.yaml")


def test_unparseable_reference_file_is_an_import_failure(tmp_path: Path) -> None:
    junk = tmp_path / "Junk_v722_March_2025.pdf"
    junk.write_bytes(b"not a pdf")
    source = ReferenceSource(
        slug="junk", label="Junk", path=junk, kind="pdf", pcf_version="7.2.2"
    )
    with pytest.raises(ImportFailure, match="cannot parse Junk_v722_March_2025.pdf"):
        parse_source(source)


def test_orphan_without_any_ancestor_fails(tmp_path: Path) -> None:
    elements = [_el("1.0", 1, None), _el("7.1.1", 3, "7.1")]
    with pytest.raises(ImportFailure, match="no existing ancestor"):
        build_pack(_synthetic_source(tmp_path), elements, _mapping("1"))


def test_unknown_prefix_fails_naming_stream_and_prefix(tmp_path: Path) -> None:
    elements = [_el("1.0", 1, None), _el("1.1", 2, "1.0")]
    with pytest.raises(ImportFailure, match=r"p2p: prefix '9\.9' matches no element"):
        build_pack(_synthetic_source(tmp_path), elements, _mapping("9.9"))


def test_unknown_function_unit_in_a_mapping_is_rejected(tmp_path: Path) -> None:
    elements = [_el("1.0", 1, None), _el("1.1", 2, "1.0")]
    with pytest.raises(ImportFailure) as caught:
        build_pack(
            _synthetic_source(tmp_path), elements, _mapping("1", unit="treasury")
        )
    assert ("bad_arg", "apqc.synthetic.includes.p2p.0") in {
        (i.code, i.element_id) for i in caught.value.issues
    }


def test_bare_level_one_prefix_selects_the_n_0_root_and_respects_max_level(
    tmp_path: Path,
) -> None:
    elements = [
        _el("1.0", 1, None),
        _el("1.1", 2, "1.0", 0),
        _el("1.2", 2, "1.0", 1),
        _el("1.1.1", 3, "1.1"),
        _el("1.1.1.1", 4, "1.1.1"),
    ]
    pack = build_pack(
        _synthetic_source(tmp_path), elements, _mapping("1", max_level=3)
    ).pack
    scope = resolve_stream(pack, "apqc.synthetic.stream.p2p")
    assert [s.component.args["code"] for s in scope] == ["1.0", "1.1", "1.1.1", "1.2"]
    assert {s.function_unit for s in scope} == {"finance"}


def test_scope_refuses_to_guess_a_missing_level() -> None:
    pack = _imported("generic").pack
    stream = value_streams(pack)[0]
    root_edge = next(e for e in pack.edges if e.from_id == stream.id)
    broken = Pack(
        id=pack.id,
        name=pack.name,
        layer=pack.layer,
        components=[
            Component(
                id=c.id,
                pattern=c.pattern,
                key=c.key,
                label=c.label,
                args={} if c.id == root_edge.to_id else c.args,
            )
            for c in pack.components
        ],
        edges=pack.edges,
    )
    with pytest.raises(ValueError, match="has no level"):
        resolve_stream(broken, stream.id)
    with pytest.raises(KeyError):
        resolve_stream(pack, "apqc.generic.stream.nope")


def test_baseline_check_can_report_diff_and_missing(tmp_path: Path) -> None:
    baselines = tmp_path / "baselines" / "generic"
    shutil.copytree(BASELINES_DIR / "generic", baselines)
    p2p = baselines / "p2p.ttl"
    p2p.write_text(
        p2p.read_text(encoding="utf-8").replace(
            '"Approve payments"@en', '"Approve payment runs"@en'
        ),
        encoding="utf-8",
    )
    (baselines / "t2r.ttl").unlink()
    by_stream = {
        c.stream: c
        for c in compare_pack(
            _imported("generic").pack, "generic", tmp_path / "baselines"
        )
    }
    assert by_stream["p2p"].status == "diff"
    assert ("Approve payments", "finance") in by_stream["p2p"].extra_in_pack
    assert by_stream["t2r"].status == "missing_baseline"
    assert by_stream["o2c"].status == "equal"


def test_generic_pack_projects_and_passes_shacl() -> None:
    graph = project(_imported("generic").pack)
    assert len(graph) > 25000


def test_cli_verify_import_guards_and_curated_mapping_protection(
    tmp_path: Path,
) -> None:
    runner = CliRunner()
    verified = runner.invoke(app, ["verify-baselines", "--industry", "generic"])
    assert verified.exit_code == 0, verified.output
    assert "equal 5, diff 0, not_comparable 0, missing_baseline 0" in verified.output

    baselines = tmp_path / "baselines"
    shutil.copytree(BASELINES_DIR / "generic", baselines / "generic")
    (baselines / "generic" / "h2r.ttl").unlink()
    mismatch = runner.invoke(
        app,
        [
            "verify-baselines",
            "--industry",
            "generic",
            "--baselines-dir",
            str(baselines),
        ],
    )
    assert mismatch.exit_code == 1
    assert "missing_baseline 1" in mismatch.output

    nothing = runner.invoke(app, ["import-apqc", "--industry", "generic"])
    assert nothing.exit_code == 1

    written = runner.invoke(
        app, ["import-apqc", "--industry", "generic", "--out-dir", str(tmp_path)]
    )
    assert written.exit_code == 0, written.output
    assert (tmp_path / "apqc-generic.json").exists()

    curated = mapping_path("retail")
    before = hashlib.sha256(curated.read_bytes()).hexdigest()
    refused = runner.invoke(app, ["draft-streams", "--industry", "retail"])
    assert refused.exit_code == 1
    assert hashlib.sha256(curated.read_bytes()).hexdigest() == before
