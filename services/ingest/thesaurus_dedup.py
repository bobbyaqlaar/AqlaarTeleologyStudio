from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from rdflib import RDF, SKOS, Graph, URIRef

NOISE_TOKENS = ("diagram", "$diagram", "ztemplate", "unused")


@dataclass
class DedupStats:
    before_concepts: int
    after_concepts: int
    dropped: int
    samples: list[tuple[str, str, str]] = field(default_factory=list)


def norm_label(label: str) -> str:
    return label.strip().casefold()


def _has_definition(graph: Graph, uri: URIRef) -> bool:
    for lit in graph.objects(uri, SKOS.definition):
        if str(lit).strip():
            return True
    return False


def _is_noisy(graph: Graph, uri: URIRef) -> bool:
    hay = str(uri).casefold()
    for n in graph.objects(uri, SKOS.notation):
        hay += " " + str(n).casefold()
    return any(tok in hay for tok in NOISE_TOKENS)


def pick_survivor(graph: Graph, candidates: list[URIRef]) -> URIRef:
    ranked = sorted(
        candidates,
        key=lambda u: (
            0 if _has_definition(graph, u) else 1,
            1 if _is_noisy(graph, u) else 0,
            str(u),
        ),
    )
    return ranked[0]


def dedupe_thesaurus_graph(graph: Graph) -> tuple[Graph, DedupStats]:
    concepts = list(graph.subjects(RDF.type, SKOS.Concept))
    groups: dict[tuple[str, str], list[URIRef]] = defaultdict(list)
    for uri in concepts:
        labels = list(graph.objects(uri, SKOS.prefLabel))
        if not labels:
            continue
        label = norm_label(str(labels[0]))
        broaders = list(graph.objects(uri, SKOS.broader))
        parent_key = str(broaders[0]) if broaders else "TOP"
        groups[(label, parent_key)].append(URIRef(uri))

    replace: dict[URIRef, URIRef] = {}
    samples: list[tuple[str, str, str]] = []
    for (label, _), members in groups.items():
        if len(members) < 2:
            continue
        survivor = pick_survivor(graph, members)
        for m in members:
            if m != survivor:
                replace[m] = survivor
                if len(samples) < 40:
                    samples.append((str(m), str(survivor), label))

    out = Graph()
    for prefix, ns in graph.namespaces():
        out.bind(prefix, ns)
    losers = set(replace)
    for s, p, o in graph:
        if s in losers:
            continue
        if o in replace:
            o = replace[o]
        out.add((s, p, o))

    after = len(list(out.subjects(RDF.type, SKOS.Concept)))
    stats = DedupStats(
        before_concepts=len(concepts),
        after_concepts=after,
        dropped=len(replace),
        samples=samples,
    )
    return out, stats


def format_dedup_report(framework: str, stats: DedupStats) -> str:
    lines = [
        f"## {framework}",
        f"- before concepts: {stats.before_concepts}",
        f"- after concepts: {stats.after_concepts}",
        f"- dropped: {stats.dropped}",
        "",
        "| loser | survivor | prefLabel |",
        "|-------|----------|-----------|",
    ]
    for loser, survivor, label in stats.samples:
        lines.append(f"| `{loser}` | `{survivor}` | {label} |")
    lines.append("")
    return "\n".join(lines)
