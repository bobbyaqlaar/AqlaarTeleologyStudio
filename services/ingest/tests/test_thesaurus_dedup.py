from rdflib import RDF, SKOS, Graph, Literal, Namespace, URIRef

from services.ingest.thesaurus_dedup import dedupe_thesaurus_graph, pick_survivor

THES = Namespace("http://ots.local/thesaurus/")


def _concept(
    g: Graph,
    uri: URIRef,
    label: str,
    *,
    broader: URIRef | None = None,
    definition: str | None = None,
    notation: str | None = None,
) -> None:
    g.add((uri, RDF.type, SKOS.Concept))
    g.add((uri, SKOS.prefLabel, Literal(label, lang="en")))
    if broader is not None:
        g.add((uri, SKOS.broader, broader))
    if definition is not None:
        g.add((uri, SKOS.definition, Literal(definition, lang="en")))
    if notation is not None:
        g.add((uri, SKOS.notation, Literal(notation)))


def test_same_label_same_broader_collapses_to_one():
    g = Graph()
    parent = THES["etom/P"]
    a = THES["etom/A"]
    b = THES["etom/B"]
    _concept(g, parent, "Parent")
    _concept(g, a, "Dup", broader=parent, definition="keep me")
    _concept(g, b, "Dup", broader=parent)
    out, stats = dedupe_thesaurus_graph(g)
    concepts = list(out.subjects(RDF.type, SKOS.Concept))
    assert len([c for c in concepts if c in (a, b)]) == 1
    assert (a, None, None) in out  # definition wins
    assert b not in list(out.subjects())
    assert stats.dropped == 1


def test_same_label_different_broader_kept():
    g = Graph()
    p1, p2 = THES["etom/P1"], THES["etom/P2"]
    a, b = THES["etom/A"], THES["etom/B"]
    _concept(g, p1, "P1")
    _concept(g, p2, "P2")
    _concept(g, a, "Final", broader=p1)
    _concept(g, b, "Final", broader=p2)
    out, stats = dedupe_thesaurus_graph(g)
    assert (a, None, None) in out and (b, None, None) in out
    assert stats.dropped == 0


def test_child_broader_rewritten_to_survivor():
    g = Graph()
    parent = THES["etom/P"]
    keep, drop, child = THES["etom/Keep"], THES["etom/Drop"], THES["etom/Child"]
    _concept(g, parent, "Parent")
    _concept(g, keep, "Dup", broader=parent, definition="yes")
    _concept(g, drop, "Dup", broader=parent)
    _concept(g, child, "Kid", broader=drop)
    out, _ = dedupe_thesaurus_graph(g)
    assert (child, SKOS.broader, keep) in out
    assert (child, SKOS.broader, drop) not in out


def test_noise_uri_loses_to_clean():
    g = Graph()
    parent = THES["sid/P"]
    clean = THES["sid/Clean"]
    noisy = THES["sid/Foo$diagram"]
    _concept(g, parent, "Parent")
    _concept(g, clean, "X", broader=parent, notation="Clean")
    _concept(g, noisy, "X", broader=parent, notation="Foo$diagram")
    assert pick_survivor(g, [noisy, clean]) == clean
