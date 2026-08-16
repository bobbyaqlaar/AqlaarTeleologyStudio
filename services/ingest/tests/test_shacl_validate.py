from rdflib import OWL, RDF, RDFS, Graph, Literal, Namespace

from services.ingest.shacl_validate import validate_graph_shacl

OTS = Namespace("http://ots.local/ontology/")


def _class_graph(*, label: str | None, unit: str | None) -> Graph:
    g = Graph()
    uri = OTS.TestClass
    g.add((uri, RDF.type, OWL.Class))
    if label is not None:
        g.add((uri, RDFS.label, Literal(label, lang="en")))
    if unit is not None:
        g.add((uri, OTS.functionUnit, Literal(unit)))
    return g


def test_missing_label_fails():
    v = validate_graph_shacl(_class_graph(label=None, unit="sales"))
    assert any("label" in x.message.lower() or "label" in x.path.lower() for x in v)


def test_invalid_function_unit_fails():
    v = validate_graph_shacl(_class_graph(label="Ok", unit="not_a_unit"))
    assert v


def test_valid_class_passes():
    assert validate_graph_shacl(_class_graph(label="Ok", unit="sales")) == []

