"""Project a template pack to RDF/OWL via the OTTR pattern catalog (maplib).

project() validates first, instantiates one DataFrame per pattern, expands with
maplib, adds opaque Turtle axioms, then checks the emitted graph with SHACL.
Any issue raises ProjectionError naming element ids — nothing is skipped
silently.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from typing import Any

import polars as pl
from pydantic import BaseModel
from rdflib import RDF, RDFS, BNode, Graph, Namespace, URIRef

from services.ingest.shacl_validate import validate_graph_shacl
from services.templates import catalog
from services.templates.axioms import arg_iri, substitute_placeholders
from services.templates.model import Pack, element_id_from_iri, element_iri
from services.templates.tracing import set_attributes, template_span
from services.templates.validate import PackIssue, validate_pack

OTSM = Namespace("http://ots.local/meta/")


class ProjectionError(Exception):
    def __init__(self, issues: Sequence[PackIssue]) -> None:
        self.issues = list(issues)
        super().__init__("; ".join(str(issue) for issue in self.issues))


class _Rows(BaseModel):
    """Rows for one pattern, keyed by parameter name."""

    signature: catalog.Signature
    rows: list[dict[str, Any]]


def _dtype(param: catalog.Param) -> pl.DataType:
    xsd = catalog.XSD
    if param.kind != "literal":
        return pl.Utf8
    if param.datatype == f"{xsd}nonNegativeInteger":
        return pl.UInt64
    if param.datatype == f"{xsd}integer":
        return pl.Int64
    if param.datatype == f"{xsd}boolean":
        return pl.Boolean
    return pl.Utf8


def _frame(rows: _Rows) -> pl.DataFrame:
    schema = {p.name: _dtype(p) for p in rows.signature.params}
    columns = {name: [row.get(name) for row in rows.rows] for name in schema}
    return pl.DataFrame(columns, schema=schema)


def _collect_rows(pack: Pack) -> dict[str, _Rows]:
    sigs = catalog.signatures()
    by_pattern: dict[str, _Rows] = {}

    def add(name: str, row: dict[str, Any]) -> None:
        if name not in by_pattern:
            by_pattern[name] = _Rows(signature=sigs[name], rows=[])
        by_pattern[name].rows.append(row)

    for component in pack.components:
        name = catalog.pattern_name(component.pattern) or ""
        add(
            name,
            {
                "iri": element_iri(component.id),
                "key": component.key,
                "label": component.label,
                "definition": component.definition,
                "sourceRef": component.source_ref,
                **component.args,
            },
        )

    for attribute in pack.attributes:
        entity = element_iri(attribute.component_id)
        prop = element_iri(attribute.id)
        add(
            catalog.ATTRIBUTE_PATTERN,
            {
                "iri": prop,
                "entity": entity,
                "key": attribute.key,
                "label": attribute.label,
                "datatype": attribute.datatype,
                "definition": attribute.definition,
                "unit": attribute.unit,
                "isKey": True if attribute.is_key else None,
            },
        )
        if attribute.min_cardinality is not None:
            add(
                "MinCardinality",
                {"cls": entity, "prop": prop, "n": attribute.min_cardinality},
            )
        if attribute.max_cardinality is not None:
            add(
                "MaxCardinality",
                {"cls": entity, "prop": prop, "n": attribute.max_cardinality},
            )

    for edge in pack.edges:
        name = catalog.pattern_name(edge.pattern) or ""
        row: dict[str, Any] = {
            "edge": element_iri(edge.id),
            "from": element_iri(edge.from_id),
            "to": element_iri(edge.to_id),
            "sourceRef": edge.source_ref,
        }
        row.update(
            {
                k: v
                for k, v in edge.args.items()
                if k not in ("minCardinality", "maxCardinality")
            }
        )
        if edge.label is not None:
            row["label"] = edge.label
        add(name, row)
        if name == "Relationship":
            for arg, sub in (
                ("minCardinality", "MinCardinality"),
                ("maxCardinality", "MaxCardinality"),
            ):
                if edge.args.get(arg) is not None:
                    add(
                        sub,
                        {"cls": row["from"], "prop": row["edge"], "n": edge.args[arg]},
                    )

    for axiom in pack.axioms:
        if axiom.form != "ottr":
            continue
        name = catalog.pattern_name(axiom.pattern or "") or ""
        row = {"axiom": element_iri(axiom.id)}
        row.update({param: arg_iri(value) for param, value in axiom.args.items()})
        add(name, row)

    return by_pattern


def _expand(by_pattern: dict[str, _Rows]) -> Graph:
    from maplib import Model

    model = Model()
    model.add_template(catalog.stottr_text())
    for name in sorted(by_pattern):
        model.map(catalog.pattern_iri(name), _frame(by_pattern[name]))
    graph = Graph()
    serialized = model.writes(format="ntriples")
    if serialized.strip():
        graph.parse(data=serialized, format="nt")
    return graph


def _owner_element_id(graph: Graph, focus: str) -> str | None:
    """Element id for a SHACL focus node; blank nodes resolve to their class."""
    element_id = element_id_from_iri(focus)
    if element_id is not None:
        return element_id
    for node in graph.all_nodes():
        if isinstance(node, BNode) and str(node) == focus:
            for subject in graph.subjects(RDFS.subClassOf, node):
                owner = element_id_from_iri(str(subject))
                if owner:
                    return owner
    return None


def project(
    pack: Pack,
    dependencies: Sequence[Pack] = (),
    *,
    shapes: Graph | None = None,
) -> Graph:
    """Pack → RDF graph (pack triples only; the metamodel is not included)."""
    with template_span(
        "project",
        role="template-projector",
        pack_id=pack.id,
        dependencies=len(dependencies),
    ) as span:
        graph = _project(pack, dependencies, shapes=shapes)
        set_attributes(span, triples=len(graph))
        return graph


def _project(
    pack: Pack,
    dependencies: Sequence[Pack] = (),
    *,
    shapes: Graph | None = None,
) -> Graph:
    issues = validate_pack(pack, dependencies)
    if issues:
        raise ProjectionError(issues)

    graph = _expand(_collect_rows(pack))

    for axiom in pack.axioms:
        if axiom.form != "turtle" or not axiom.turtle:
            continue
        graph.parse(data=substitute_placeholders(axiom.turtle), format="turtle")
        axiom_iri = URIRef(element_iri(axiom.id))
        graph.add((axiom_iri, RDF.type, OTSM.Axiom))
        if axiom.anchor_id:
            graph.add((axiom_iri, OTSM.anchor, URIRef(element_iri(axiom.anchor_id))))

    check = Graph()
    check.parse(catalog.METAMODEL_PATH, format="turtle")
    for dep in dependencies:
        check += project(dep, _dependencies_of(dep, dependencies))
    check += graph

    shapes_graph = shapes
    if shapes_graph is None:
        shapes_graph = Graph()
        shapes_graph.parse(catalog.SHAPES_PATH, format="turtle")

    violations = validate_graph_shacl(check, shapes_graph)
    if violations:
        raise ProjectionError(
            [
                PackIssue(
                    code="shacl",
                    element_id=_owner_element_id(check, violation.focus),
                    message=f"{violation.message} (focus {violation.focus}, path {violation.path or '-'})",
                )
                for violation in violations
            ]
        )
    return graph


def _dependencies_of(pack: Pack, pool: Sequence[Pack]) -> list[Pack]:
    by_id = {p.id: p for p in pool}
    return [by_id[d] for d in pack.dependencies if d in by_id]


def element_counts(graph: Graph) -> dict[str, int]:
    """Instances per otsm type — for CLI summaries that name their scope."""
    counts: dict[str, int] = defaultdict(int)
    for _, _, cls in graph.triples((None, RDF.type, None)):
        if str(cls).startswith(str(OTSM)):
            counts[str(cls)[len(str(OTSM)) :]] += 1
    return dict(sorted(counts.items()))
