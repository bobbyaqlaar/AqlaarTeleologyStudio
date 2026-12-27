"""PB-126 — the curated APQC -> eTOM alignments are reachable.

`alignments.ttl` carried curated `skos:exactMatch` links nothing could read: it
declared no `skos:Concept`, and the graph the URI names (`apqc`) was asked first
and answered "declared, no match".
"""

from __future__ import annotations

import asyncio
import re

import pytest

import fuseki_client as fc

APQC = "http://ots.local/thesaurus/apqc/10_3"
UNALIGNED = "http://ots.local/thesaurus/apqc/10_1"
ORDER = "http://ots.local/thesaurus/schema/Order"
ETOM = "http://ots.local/thesaurus/etom/etom_EARoot_EA5_EA1_EA8_EA10406"
ALIGNMENT = re.compile(
    r"<(http://ots\.local/thesaurus/apqc/[^>]+)> a skos:Concept ;\s+"
    r"skos:exactMatch ([^.]*<[^>]+>(?:,\s+<[^>]+>)*) \."
)


def _read(framework: str) -> str:
    return (fc.THESAURUS_DIR / f"{framework}.ttl").read_text(encoding="utf-8")


class GraphClient(fc.FusekiClient):
    """Answers the resolve query per graph: (match, label), or silence."""

    def __init__(self, graphs: dict[str, tuple[str | None, str | None]]) -> None:
        super().__init__()
        self._graphs = graphs
        self.loaded: list[str] = []
        self.broken: set[str] = set()

    async def ensure_thesaurus_loaded(self, framework: str) -> None:
        if framework in self.broken:
            raise fc.FusekiError(f"cannot load {framework}")
        self.loaded.append(framework)

    async def query(self, sparql: str) -> dict:
        assert " a skos:Concept ." in sparql  # the query stays strict
        found = re.search(r"GRAPH <urn:ots:thesaurus:([^>]+)>", sparql)
        assert found, sparql
        answer = self._graphs.get(found.group(1))
        if answer is None:
            return {"results": {"bindings": []}}
        binding = {
            key: {"value": value}
            for key, value in zip(("match", "label"), answer, strict=True)
            if value is not None
        }
        return {"results": {"bindings": [binding]}}


def test_every_alignment_is_declared_and_names_one_seed() -> None:
    ttl = _read("alignments")
    rows = ALIGNMENT.findall(ttl)
    assert len(rows) == 30
    assert ttl.count("skos:exactMatch") == 30
    # Two seeds for one concept would let the store choose (the query has
    # LIMIT 1 and no order).
    assert [uri for uri, seeds in rows if seeds.count("<") != 1] == []
    etom = _read("etom")
    assert [s for _, s in rows if f"{s} a skos:Concept" not in etom] == []


def test_an_aligned_concept_resolves_to_etom_with_its_own_name() -> None:
    client = GraphClient(
        {"apqc": (None, "Maintain assets"), "alignments": (ETOM, None)}
    )
    assert asyncio.run(client.resolve_concept_exact_match(APQC)) == (
        ETOM,
        "Maintain assets",
    )
    assert client.loaded == ["apqc", "alignments"]


def test_a_concept_with_no_alignment_is_still_its_own_seed() -> None:
    client = GraphClient({"apqc": (None, "Manage property")})
    assert asyncio.run(client.resolve_concept_exact_match(UNALIGNED)) == (
        UNALIGNED,
        "Manage property",
    )
    # PB-125's bound: one small graph more, never the scan.
    assert client.loaded == ["apqc", "alignments"]


def test_an_unreadable_alignments_graph_is_an_error_not_another_seed() -> None:
    client = GraphClient({"apqc": (None, "Maintain assets")})
    client.broken = {"alignments"}
    with pytest.raises(fc.FusekiError, match="cannot load alignments"):
        asyncio.run(client.resolve_concept_exact_match(APQC))


def test_the_match_graphs_are_the_files_that_hold_matches() -> None:
    holding = {
        name
        for name in fc.FusekiClient.list_thesauri()
        if "skos:exactMatch" in _read(name)
    }
    assert set(fc.EXACT_MATCH_GRAPHS) == holding


class MatchClient(fc.FusekiClient):
    def __init__(self) -> None:
        super().__init__()
        self.loaded: list[str] = []
        self.sparql: list[str] = []

    async def ensure_thesaurus_loaded(self, framework: str) -> None:
        self.loaded.append(framework)

    async def query(self, sparql: str) -> dict:
        self.sparql.append(sparql)
        return {"results": {"bindings": [{"concept": {"value": APQC}}]}}


def test_asking_which_concepts_match_loads_only_the_small_graphs() -> None:
    client = MatchClient()
    assert asyncio.run(client.concepts_with_exact_match([APQC, UNALIGNED])) == {APQC}
    assert client.loaded == list(fc.EXACT_MATCH_GRAPHS)
    assert f"<{APQC}>" in client.sparql[0]
    assert f"<{UNALIGNED}>" in client.sparql[0]
    # Every concept in those files has a link today, so the data cannot show
    # that the query asks for one.
    assert "a skos:Concept ; skos:exactMatch ?match" in client.sparql[0]


def test_only_thesaurus_uris_reach_the_query() -> None:
    client = MatchClient()
    hostile = "http://ots.local/thesaurus/apqc/x> } } DROP ALL #"
    assert asyncio.run(client.concepts_with_exact_match([hostile, "urn:x"])) == set()
    assert client.sparql == []
    assert client.loaded == []


def test_all_alignments_resolve_on_the_live_store() -> None:
    """The measurement that opened this change: 0 of 30 before it."""

    class Probe(fc.FusekiClient):
        @staticmethod
        def thesaurus_graph_uri(framework: str) -> str:
            return f"urn:ots:test-pb126:{framework}"

    rows = dict(ALIGNMENT.findall(_read("alignments")))
    assert rows

    async def run() -> tuple[dict[str, tuple[str, str]], set[str]]:
        client = Probe()
        await client.ensure_dataset()
        touched = {"apqc", *fc.EXACT_MATCH_GRAPHS}
        try:
            resolved = {
                uri: await client.resolve_concept_exact_match(uri) for uri in rows
            }
            matched = await client.concepts_with_exact_match([*rows, UNALIGNED, ORDER])
        finally:
            for name in touched:
                await client.clear_graph(client.thesaurus_graph_uri(name))
        return resolved, matched

    resolved, matched = asyncio.run(run())
    assert {uri: f"<{seed}>" for uri, (seed, _) in resolved.items()} == rows
    assert resolved[APQC][1] == "Maintain assets"
    assert matched == {*rows, ORDER}
