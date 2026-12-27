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


def test_only_alignments_declares_another_frameworks_concept() -> None:
    """The one property of the data the shortcut rests on.

    If some graph declared another framework's concept as a `skos:Concept`, the
    shortcut could answer from the wrong graph. `alignments` does so on purpose
    since PB-126 and the resolver asks it by name; no other graph may.
    """
    cross: set[str] = set()
    declared: dict[str, set[str]] = {}
    for framework in fc.FusekiClient.list_thesauri():
        ttl = (fc.THESAURUS_DIR / f"{framework}.ttl").read_text(encoding="utf-8")
        found = CONCEPT_DECL.findall(ttl)
        declared[framework] = {uri for uri, _ in found}
        cross |= {framework for _, named in found if named != framework}
    assert sum(len(uris) for uris in declared.values()) > 29_000
    assert cross == {"alignments"}
    # Each one is also declared by the thesaurus its URI names, which is where
    # its label comes from.
    assert declared["alignments"] <= declared["apqc"]
