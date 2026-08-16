from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pyshacl import validate as pyshacl_validate
from rdflib import Graph, Namespace, RDF


@dataclass(frozen=True)
class ShaclViolation:
    focus: str
    path: str
    message: str
    severity: str = "Violation"


def shapes_path() -> Path:
    return Path(__file__).resolve().parent / "shapes.ttl"


def load_shapes() -> Graph:
    g = Graph()
    g.parse(shapes_path(), format="turtle")
    return g


def validate_graph_shacl(data_graph: Graph, shapes: Graph | None = None) -> list[ShaclViolation]:
    shapes_graph = shapes if shapes is not None else load_shapes()
    conforms, report_graph, _ = pyshacl_validate(
        data_graph,
        shacl_graph=shapes_graph,
        inference="rdfs",
        abort_on_first=False,
        meta_shacl=False,
    )
    if conforms:
        return []

    SH = Namespace("http://www.w3.org/ns/shacl#")

    violations: list[ShaclViolation] = []
    for result in report_graph.subjects(RDF.type, SH.ValidationResult):
        messages = list(report_graph.objects(result, SH.resultMessage))
        focus_nodes = list(report_graph.objects(result, SH.focusNode))
        paths = list(report_graph.objects(result, SH.resultPath))
        severities = list(report_graph.objects(result, SH.resultSeverity))

        message = str(messages[0]) if messages else ""
        focus = str(focus_nodes[0]) if focus_nodes else ""
        path = str(paths[0]) if paths else ""
        severity = str(severities[0]) if severities else "Violation"

        violations.append(ShaclViolation(focus=focus, path=path, message=message, severity=severity))

    return violations

