"""PB-125 — resolving a thesaurus concept must not scan every thesaurus.

`resolve_concept_exact_match` looped over all 17 graphs in `sorted()` order and
called `ensure_thesaurus_loaded` on each until one answered. `schema` sorts
16th, so promoting a Schema.org concept uploaded `alignments`, `apqc`, eleven
`apqc_*` variants, `dc` and `etom` — 12.9 MB of TTL — to answer a lookup in a
1,091-byte graph. Each upload is a PUT with a 60-second ceiling
(`fuseki_client.py:155`) and the loop has no overall deadline, so the worst case
is minutes: measured 7.4s cold and 2.1s warm on an idle machine, and a
120-second non-answer on a busy one.

A concept URI already names its framework, so none of that scanning is needed.
The tests here pin the shortcut AND the one property of the shipped data it
rests on, so the shortcut cannot start lying if the data changes.
"""

from __future__ import annotations

import asyncio
import re

import fuseki_client as fc

CONCEPT_DECL = re.compile(
    r"<(http://ots\.local/thesaurus/([^/>]+)/[^>]+)>\s+a\s+skos:Concept"
)
GRAPH_IN_QUERY = re.compile(r"GRAPH <urn:ots:thesaurus:([^>]+)>")
SCHEMA_ORDER = "http://ots.local/thesaurus/schema/Order"
SID_CONCEPT = "http://ots.local/thesaurus/sid/sid_EARoot_EA4_EA1_EA10_EA843"


class RecordingClient(fc.FusekiClient):
    """Answers from a declared set of graphs and records what it touched.

    Nothing here talks to Fuseki: `ensure_thesaurus_loaded` is the expensive
    call this change is about, so the test counts it instead of paying it.
    """

    def __init__(self, answering: set[str]) -> None:
        super().__init__()
        self.loaded: list[str] = []
        self.queried: list[str] = []
        self._answering = answering

    async def ensure_thesaurus_loaded(self, framework: str) -> None:
        self.loaded.append(framework)

    async def query(self, sparql: str) -> dict:
        found = GRAPH_IN_QUERY.search(sparql)
        assert found, sparql
        graph = found.group(1)
        self.queried.append(graph)
        if graph not in self._answering:
            return {"results": {"bindings": []}}
        return {
            "results": {
                "bindings": [
                    {
                        "label": {"value": "Order"},
                        "match": {"value": "https://schema.org/Order"},
                    }
                ]
            }
        }


def test_framework_comes_from_the_concept_uri() -> None:
    client = fc.FusekiClient()
    assert client.framework_from_concept_uri(SCHEMA_ORDER) == "schema"
    assert client.framework_from_concept_uri(SID_CONCEPT) == "sid"
    assert (
        client.framework_from_concept_uri("http://ots.local/thesaurus/apqc_retail/10_1")
        == "apqc_retail"
    )


def test_framework_is_none_when_the_uri_names_nothing_we_ship() -> None:
    client = fc.FusekiClient()
    # A framework segment we do not have on disk is not a framework. It must
    # not reach a SPARQL graph name, and the caller must fall back rather than
    # query `urn:ots:thesaurus:<whatever the URI said>`.
    assert (
        client.framework_from_concept_uri("http://ots.local/thesaurus/notathesaurus/X")
        is None
    )
    # A seed IRI is not a thesaurus concept URI.
    assert client.framework_from_concept_uri("https://schema.org/Order") is None
    # No framework segment at all.
    assert client.framework_from_concept_uri("http://ots.local/thesaurus/") is None


def test_resolve_loads_only_the_graph_the_uri_names() -> None:
    client = RecordingClient({"schema"})
    seed_iri, label = asyncio.run(client.resolve_concept_exact_match(SCHEMA_ORDER))
    assert seed_iri == "https://schema.org/Order"
    assert label == "Order"
    # The whole point: one graph, not sixteen.
    assert client.loaded == ["schema"]
    assert client.queried == ["schema"]


def test_resolve_loads_only_one_graph_for_the_last_sorting_framework() -> None:
    # `sid` sorts last of the 17 and is the largest TTL (3.9 MB), so under the
    # scan it was the worst case for anything it did not answer.
    client = RecordingClient({"sid"})
    seed_iri, label = asyncio.run(client.resolve_concept_exact_match(SID_CONCEPT))
    assert seed_iri == "https://schema.org/Order"
    assert label == "Order"
    assert client.loaded == ["sid"]


def test_resolve_falls_back_to_the_scan_when_the_named_graph_is_silent() -> None:
    # The shortcut is an optimisation, not a new rule: a concept that resolves
    # today through some other graph must still resolve.
    client = RecordingClient({"etom"})
    seed_iri, _ = asyncio.run(client.resolve_concept_exact_match(SCHEMA_ORDER))
    assert seed_iri == "https://schema.org/Order"
    assert client.loaded[0] == "schema"
    # And the named graph is not paid for twice.
    assert client.loaded.count("schema") == 1
    assert "etom" in client.loaded


def test_resolve_scans_everything_when_the_uri_names_no_framework() -> None:
    client = RecordingClient(set())
    unknown = "http://ots.local/thesaurus/notathesaurus/X"
    try:
        asyncio.run(client.resolve_concept_exact_match(unknown))
    except fc.FusekiError as error:
        assert "Thesaurus concept not found" in str(error)
        assert error.status_code == 404
    else:  # pragma: no cover - the call must raise
        raise AssertionError("expected FusekiError for an unknown concept")
    assert client.loaded == fc.FusekiClient.list_thesauri()


def test_no_graph_declares_another_frameworks_concept() -> None:
    """The one property of the data the shortcut rests on.

    If some graph declared another framework's concept as a `skos:Concept`, the
    shortcut could answer from the wrong graph. It does not happen in the data
    we ship, and this fails if that changes.
    """
    cross: list[tuple[str, str]] = []
    declared = 0
    for framework in fc.FusekiClient.list_thesauri():
        ttl = (fc.THESAURUS_DIR / f"{framework}.ttl").read_text(encoding="utf-8")
        for match in CONCEPT_DECL.finditer(ttl):
            declared += 1
            if match.group(2) != framework:
                cross.append((framework, match.group(1)))
    assert declared > 29_000, declared
    assert cross == []


def test_alignments_exact_matches_are_unreachable_pb_126() -> None:
    """Pins a defect this change does NOT fix.

    `alignments.ttl` carries curated `skos:exactMatch` triples and declares no
    `skos:Concept` at all, while the resolve query requires
    `{concept} a skos:Concept` in the same graph. So that graph can never
    satisfy the query and those alignments are unreachable through this path.
    Which seed an APQC concept should promote to is a product decision — see
    PB-126. When it is taken, this test fails and names the row.
    """
    ttl = (fc.THESAURUS_DIR / "alignments.ttl").read_text(encoding="utf-8")
    assert ttl.count("skos:exactMatch") == 30
    assert len(CONCEPT_DECL.findall(ttl)) == 0
