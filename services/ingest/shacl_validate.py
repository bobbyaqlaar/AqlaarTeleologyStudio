from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pyshacl import validate as pyshacl_validate
from rdflib import Graph, Literal, Namespace, OWL, RDF, RDFS, URIRef


@dataclass(frozen=True)
class ShaclViolation:
    focus: str
    path: str
    message: str
    severity: str = "Violation"


OTS = Namespace("http://ots.local/ontology/")


def shapes_path() -> Path:
    return Path(__file__).resolve().parent / "shapes.ttl"


def load_shapes() -> Graph:
    g = Graph()
    g.parse(shapes_path(), format="turtle")
    return g


def build_class_candidate_graph(
    *,
    uri: str,
    label: str | None,
    function_unit: str | None,
) -> Graph:
    g = Graph()
    class_uri = URIRef(uri)
    g.add((class_uri, RDF.type, OWL.Class))
    if label is not None:
        g.add((class_uri, RDFS.label, Literal(label, lang="en")))
    if function_unit not in (None, ""):
        g.add((class_uri, OTS.functionUnit, Literal(function_unit)))
    return g


def validate_graph_shacl(
    data_graph: Graph, shapes: Graph | None = None
) -> list[ShaclViolation]:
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

        violations.append(
            ShaclViolation(focus=focus, path=path, message=message, severity=severity)
        )

    return violations
