from pathlib import Path

from rdflib import RDF, SKOS

from services.ingest.emitters.skos import emit
from services.ingest.models import Framework, ProcessElement


def _el(id: str, name: str, parent: str | None) -> ProcessElement:
    return ProcessElement(
        id=id,
        framework=Framework.ETOM,
        level=2,
        name=name,
        parent_id=parent,
    )


def test_etom_emit_skips_same_name_parent(tmp_path: Path):
    els = [
        _el("1", "Root", None),
        _el("1.1", "Dup", "1"),
        _el("1.1.diagram", "Dup", "1"),
        _el("1.2", "Other", "1"),
    ]
    g = emit("etom", els, tmp_path / "etom.ttl")
    labels = [
        str(o)
        for s in g.subjects(RDF.type, SKOS.Concept)
        for o in g.objects(s, SKOS.prefLabel)
    ]
    assert labels.count("Dup") == 1
    assert labels.count("Other") == 1


def test_apqc_emit_keeps_same_name_parent(tmp_path: Path):
    els = [
        ProcessElement(id="1", framework=Framework.APQC, level=1, name="Root"),
        ProcessElement(
            id="1.1", framework=Framework.APQC, level=2, name="Dup", parent_id="1"
        ),
        ProcessElement(
            id="1.2", framework=Framework.APQC, level=2, name="Dup", parent_id="1"
        ),
    ]
    g = emit("apqc", els, tmp_path / "apqc.ttl")
    labels = [
        str(o)
        for s in g.subjects(RDF.type, SKOS.Concept)
        for o in g.objects(s, SKOS.prefLabel)
    ]
    assert labels.count("Dup") == 2
