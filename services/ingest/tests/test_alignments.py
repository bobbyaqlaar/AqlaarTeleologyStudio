"""PB-126 — the emitter declares what it aligns, and the shipped file is its output."""

from pathlib import Path

import yaml
from rdflib import RDF, SKOS, Graph, URIRef

from services.ingest.align import emit_alignment_ttl

REPO = Path(__file__).resolve().parents[3]
YAML = REPO / "services" / "ingest" / "mapping" / "alignments" / "apqc-etom.yaml"
SHIPPED = REPO / "data" / "thesaurus" / "alignments.ttl"


def test_emit_declares_only_the_aligned_concept(tmp_path: Path):
    pairs = [
        {"apqc_id": "10.3", "etom_id": "etom:A", "status": "approved"},
        {"apqc_id": "9.0", "etom_id": "etom:B", "status": "rejected"},
    ]
    source = tmp_path / "pairs.yaml"
    source.write_text(yaml.safe_dump(pairs))
    out = tmp_path / "alignments.ttl"
    assert emit_alignment_ttl(source, out) == 1
    apqc = URIRef("http://ots.local/thesaurus/apqc/10_3")
    etom = URIRef("http://ots.local/thesaurus/etom/etom_A")
    # The eTOM side is declared by etom.ttl; declaring it here would make this
    # graph answer for it.
    assert set(Graph().parse(out)) == {
        (apqc, RDF.type, SKOS.Concept),
        (apqc, SKOS.exactMatch, etom),
    }


def test_shipped_file_is_what_the_reviewed_pairs_emit(tmp_path: Path):
    out = tmp_path / "alignments.ttl"
    assert emit_alignment_ttl(YAML, out) == 30
    assert out.read_text() == SHIPPED.read_text()
