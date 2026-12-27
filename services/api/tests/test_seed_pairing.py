"""PB-127 — which concept is promoted is a fact only the server holds.

`thesaurus-panel.tsx` decided whether to show `Demote` for a concept with
`equivalentSeeds.length > 0`. `equivalentSeeds` belongs to the CLASS, so one
promoted concept turned `Demote` on for every promotable concept the class had,
and the click then sent a concept URI that was never promoted.

The panel cannot fix that: it holds concept URIs
(`http://ots.local/thesaurus/schema/Order`) and seed IRIs
(`https://schema.org/Order`), and the mapping between them is in the thesaurus
graphs. `enrich_equivalent_seeds` already resolves every mapped concept and
caches the pairing, then throws it away. These tests pin the pairing it now
keeps.
"""

from __future__ import annotations

import asyncio

import fuseki_client as fc

ENG = "eng-test"
CLASS = "http://ots.local/ontology/AcceptAndValidateSalesOrders_3_5_4_1"
ORDER = "http://ots.local/thesaurus/schema/Order"
ORGANIZATION = "http://ots.local/thesaurus/schema/Organization"
APQC = "http://ots.local/thesaurus/apqc/10_1_1_1"
ORDER_SEED = "https://schema.org/Order"
ORGANIZATION_SEED = "https://schema.org/Organization"


class StubClient(fc.FusekiClient):
    """Answers the calls `enrich_equivalent_seeds` makes, and nothing else."""

    def __init__(
        self,
        seeds: list[str] | None,
        resolve: dict[str, str],
        matched: frozenset[str] | None = frozenset(),
    ) -> None:
        super().__init__()
        self._matched = matched
        self._seeds = seeds
        self._resolve = resolve
        self.resolved: list[str] = []

    async def fetch_graph(self, graph_uri: str) -> list[dict]:
        assert graph_uri == self.seeds_graph_uri(ENG), graph_uri
        if self._seeds is None:
            raise fc.FusekiError("no such graph", 404)
        return [{"uri": uri, "label": uri.split("/")[-1]} for uri in self._seeds]

    async def concepts_with_exact_match(self, concept_uris: list[str]) -> set[str]:
        if self._matched is None:
            raise fc.FusekiError("alignments cannot be read")
        return set(self._matched) & set(concept_uris)

    async def resolve_concept_exact_match(self, concept_uri: str) -> tuple[str, str]:
        self.resolved.append(concept_uri)
        if concept_uri not in self._resolve:
            raise fc.FusekiError(f"Thesaurus concept not found: {concept_uri}", 404)
        return self._resolve[concept_uri], concept_uri.split("/")[-1]


def one_class(concepts: list[str], seeds: list[str] | None = None) -> dict:
    return {
        "uri": CLASS,
        "label": "Accept and validate sales orders",
        "functionUnit": "sales",
        "linkedBpmnElements": [],
        "mappedConcepts": list(concepts),
        "supportsGoals": [],
        "equivalentSeeds": list(seeds or []),
    }


def enrich(client: StubClient, item: dict) -> dict:
    return asyncio.run(client.enrich_equivalent_seeds(ENG, [item]))[0]


def test_only_the_promoted_concept_is_named() -> None:
    """The case the `length > 0` expression got wrong.

    Two promotable concepts on one class, one of them promoted. The old test
    said "this class has a seed" and the panel drew `Demote` on both rows.
    """
    client = StubClient(
        seeds=[ORDER_SEED],
        resolve={ORDER: ORDER_SEED, ORGANIZATION: ORGANIZATION_SEED},
    )
    result = enrich(client, one_class([ORDER, ORGANIZATION]))
    assert result["promotedConcepts"] == [ORDER]
    assert result["equivalentSeeds"] == [ORDER_SEED]


def test_a_class_with_no_promoted_concept_says_so() -> None:
    client = StubClient(seeds=[ORGANIZATION_SEED], resolve={ORDER: ORDER_SEED})
    result = enrich(client, one_class([ORDER]))
    assert result["promotedConcepts"] == []
    assert result["equivalentSeeds"] == []


def test_two_concepts_resolving_to_one_seed_are_both_promoted() -> None:
    """`equivalentSeeds` de-duplicates seed IRIs; concepts must not be dropped with it."""
    client = StubClient(
        seeds=[ORDER_SEED],
        resolve={ORDER: ORDER_SEED, APQC: ORDER_SEED},
    )
    result = enrich(client, one_class([ORDER, APQC]))
    assert result["promotedConcepts"] == [ORDER, APQC]
    assert result["equivalentSeeds"] == [ORDER_SEED]


def test_a_seed_already_on_the_class_counts_as_promoted() -> None:
    """`promote_seed` writes `class owl:equivalentClass seed` into the stream graph.

    A class can therefore carry the seed before enrichment runs. The concept
    that resolves to it is promoted, which is what `demote_seed` undoes.
    """
    client = StubClient(seeds=[ORDER_SEED], resolve={ORDER: ORDER_SEED})
    result = enrich(client, one_class([ORDER], seeds=[ORDER_SEED]))
    assert result["promotedConcepts"] == [ORDER]
    assert result["equivalentSeeds"] == [ORDER_SEED]


def test_an_unresolvable_concept_is_not_promoted_and_does_not_raise() -> None:
    client = StubClient(seeds=[ORDER_SEED], resolve={ORDER: ORDER_SEED})
    result = enrich(
        client, one_class([ORDER, "http://ots.local/thesaurus/schema/Nope"])
    )
    assert result["promotedConcepts"] == [ORDER]


def test_the_field_is_set_when_the_seeds_graph_is_missing() -> None:
    """One of two early returns. An absent field would be a third state."""
    client = StubClient(seeds=None, resolve={ORDER: ORDER_SEED})
    result = enrich(client, one_class([ORDER]))
    assert result["promotedConcepts"] == []
    assert client.resolved == []


def test_the_field_is_set_when_the_seeds_graph_is_empty() -> None:
    """The other early return."""
    client = StubClient(seeds=[], resolve={ORDER: ORDER_SEED})
    result = enrich(client, one_class([ORDER]))
    assert result["promotedConcepts"] == []
    assert client.resolved == []


def test_a_class_with_no_mapped_concept_gets_an_empty_list() -> None:
    client = StubClient(seeds=[ORDER_SEED], resolve={})
    result = enrich(client, one_class([]))
    assert result["promotedConcepts"] == []


def test_the_model_carries_the_pairing_under_its_wire_name() -> None:
    from models import OwlClassModel

    model = OwlClassModel(
        uri=CLASS,
        label="Accept and validate sales orders",
        promotedConcepts=[ORDER],
        equivalentSeeds=[ORDER_SEED],
    )
    assert model.promoted_concepts == [ORDER]
    dumped = model.model_dump(by_alias=True)
    assert dumped["promotedConcepts"] == [ORDER]
    # Always present, never None: the web side treats a MISSING field as
    # "the server did not say", which is a different thing from "none".
    assert (
        OwlClassModel(uri=CLASS, label="x").model_dump(by_alias=True)[
            "promotedConcepts"
        ]
        == []
    )


def test_the_field_is_derived_and_never_passed_through() -> None:
    """A value that arrives with the dict is replaced, not kept.

    `setdefault` would have let a stale `promotedConcepts` survive the two
    early returns. Nothing builds one today, which is exactly why this has to
    be a test rather than a comment.
    """
    item = one_class([ORDER])
    item["promotedConcepts"] = ["http://ots.local/thesaurus/schema/Stale"]
    client = StubClient(seeds=[], resolve={ORDER: ORDER_SEED})
    assert enrich(client, item)["promotedConcepts"] == []


def test_promotable_concepts_are_named_with_or_without_seeds() -> None:
    """PB-126: the panel offers Promote for these, before any seed exists."""
    for seeds in (None, [], [ORGANIZATION_SEED]):
        client = StubClient(seeds=seeds, resolve={}, matched=frozenset({APQC}))
        result = enrich(client, one_class([ORDER, APQC]))
        assert result["promotableConcepts"] == [APQC], seeds


def test_promotable_is_null_when_it_could_not_be_asked(caplog) -> None:
    """`null` is "could not ask"; `[]` is "none". The page still loads."""
    client = StubClient(seeds=[ORDER_SEED], resolve={ORDER: ORDER_SEED}, matched=None)
    result = enrich(client, one_class([ORDER]))
    assert result["promotableConcepts"] is None
    assert result["promotedConcepts"] == [ORDER]
    assert "alignments cannot be read" in caplog.text


def test_the_model_carries_promotable_under_its_wire_name() -> None:
    from models import OwlClassModel

    def wire(**fields: object) -> object:
        model = OwlClassModel(uri=CLASS, label="x", **fields)
        return model.model_dump(by_alias=True)["promotableConcepts"]

    assert wire(promotableConcepts=[APQC]) == [APQC]
    assert wire(promotableConcepts=[]) == []
    assert wire() is None
