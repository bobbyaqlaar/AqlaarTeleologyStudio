"""Do the imported packs carry today's baseline content?

For each value stream of an APQC pack, the committed baseline
data/baselines/{slug}/{stream}.ttl classes — (label, ots:functionUnit) — must
equal, as a multiset, the pack's resolved stream scope (label, functionUnit)
plus the stream's root class the TTL emitter adds (label only). One function,
used by the CLI and the tests.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from pydantic import BaseModel, Field

from rdflib import OWL, RDF, RDFS, Graph, Namespace

from services.ingest.emitters.ttl import STREAM_ROOTS
from services.templates.model import Pack
from services.templates.scope import resolve_stream, value_streams
from services.templates.tracing import set_attributes, template_span

BASELINES_DIR = Path(__file__).resolve().parents[3] / "data" / "baselines"
OTS_ONTOLOGY = Namespace("http://ots.local/ontology/")

# The comparison outcomes, in reporting order — the one list (CLI and spans read it).
STATUSES = ("equal", "diff", "not_comparable", "missing_baseline")

# Committed baselines that were NOT generated from this pack's source, so a
# comparison would be meaningless (reported, never counted as a pass).
NOT_COMPARABLE = {
    "telecom": "committed telecom baselines are TM Forum eTOM; this pack is the APQC Telecom PCF",
}


class StreamComparison(BaseModel):
    pack_id: str
    stream: str
    status: str  # one of STATUSES
    baseline_count: int = 0
    pack_count: int = 0
    missing_from_pack: list[tuple[str, str | None]] = Field(default_factory=list)
    extra_in_pack: list[tuple[str, str | None]] = Field(default_factory=list)
    reason: str | None = None

    def line(self) -> str:
        head = f"{self.pack_id} {self.stream}: {self.status.upper()}"
        if self.status in ("equal", "diff"):
            head += f" (baseline {self.baseline_count} classes, pack scope {self.pack_count} incl. stream root)"
        if self.reason:
            head += f" — {self.reason}"
        if self.status == "diff":
            head += f"; missing from pack {self.missing_from_pack[:5]}; extra in pack {self.extra_in_pack[:5]}"
        return head


def _stream_key(stream_component_key: str) -> str:
    return stream_component_key.rsplit(":", 1)[-1]


def baseline_classes(ttl_path: Path) -> Counter:
    graph = Graph().parse(ttl_path, format="turtle")
    found: Counter = Counter()
    for cls in set(graph.subjects(RDF.type, OWL.Class)):
        label = graph.value(cls, RDFS.label)
        unit = graph.value(cls, OTS_ONTOLOGY.functionUnit)
        found[(str(label), str(unit) if unit is not None else None)] += 1
    return found


def compare_pack(
    pack: Pack, slug: str, baselines_dir: Path = BASELINES_DIR
) -> list[StreamComparison]:
    with template_span(
        "verify_baselines", role="template-verifier", pack_id=pack.id, slug=slug
    ) as span:
        results = _compare_pack(pack, slug, baselines_dir)
        counts = dict.fromkeys(STATUSES, 0)
        for result in results:
            counts[result.status] += 1
        set_attributes(span, streams=len(results), **counts)
        return results


def _compare_pack(
    pack: Pack, slug: str, baselines_dir: Path = BASELINES_DIR
) -> list[StreamComparison]:
    results: list[StreamComparison] = []
    for stream in sorted(value_streams(pack), key=lambda c: c.key):
        key = _stream_key(stream.key)
        if slug in NOT_COMPARABLE:
            results.append(
                StreamComparison(
                    pack_id=pack.id,
                    stream=key,
                    status="not_comparable",
                    reason=NOT_COMPARABLE[slug],
                )
            )
            continue
        ttl = baselines_dir / slug / f"{key}.ttl"
        if not ttl.exists():
            results.append(
                StreamComparison(
                    pack_id=pack.id,
                    stream=key,
                    status="missing_baseline",
                    reason=f"no {ttl.name} under {slug}",
                )
            )
            continue
        expected = baseline_classes(ttl)
        actual: Counter = Counter(
            (scoped.component.label, scoped.function_unit)
            for scoped in resolve_stream(pack, stream.id)
        )
        actual[(STREAM_ROOTS[key][1], None)] += 1
        results.append(
            StreamComparison(
                pack_id=pack.id,
                stream=key,
                status="equal" if expected == actual else "diff",
                baseline_count=sum(expected.values()),
                pack_count=sum(actual.values()),
                missing_from_pack=sorted((expected - actual).elements(), key=str),
                extra_in_pack=sorted((actual - expected).elements(), key=str),
            )
        )
    return results
