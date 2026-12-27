import assert from "node:assert/strict";
import { test } from "node:test";

import {
  type ConceptSeedState,
  conceptSeedState,
  describeUnknownSeedBadge,
  describeUnknownSeedState,
  isPromotableConcept,
} from "@/lib/ontology/seed-promotion";

const ORDER = "http://ots.local/thesaurus/schema/Order";
const ORGANIZATION = "http://ots.local/thesaurus/schema/Organization";
const ORDER_SEED = "https://schema.org/Order";

test("the promoted concept is promoted and its sibling is not", () => {
  // PB-127: this is the case `equivalentSeeds.length > 0` got wrong. One class,
  // two promotable concepts, one of them promoted — the old expression said
  // "promoted" for both and offered Demote on a concept nobody promoted.
  const owlClass = {
    promotedConcepts: [ORDER],
    equivalentSeeds: [ORDER_SEED],
  };
  assert.equal(conceptSeedState(owlClass, ORDER), "promoted");
  assert.equal(conceptSeedState(owlClass, ORGANIZATION), "not-promoted");
});

test("an empty list from the server means nothing is promoted", () => {
  const owlClass = { promotedConcepts: [], equivalentSeeds: [] };
  assert.equal(conceptSeedState(owlClass, ORDER), "not-promoted");
});

test("a class with seeds but no pairing is unknown, not a guess", () => {
  // denied-vs-missing. An API older than this change sends equivalentSeeds and
  // no promotedConcepts. "The server did not say" is not "no", and it is not
  // "yes for every concept" either — which is exactly what the panel used to
  // render.
  const owlClass = { equivalentSeeds: [ORDER_SEED] };
  assert.equal(conceptSeedState(owlClass, ORDER), "unknown");
  assert.equal(conceptSeedState(owlClass, ORGANIZATION), "unknown");
});

test("no pairing and no seeds is not promoted, because there is nothing to be", () => {
  assert.equal(conceptSeedState({ equivalentSeeds: [] }, ORDER), "not-promoted");
  assert.equal(conceptSeedState({}, ORDER), "not-promoted");
});

test("no class at all is unknown", () => {
  assert.equal(conceptSeedState(null, ORDER), "unknown");
});

test("the pairing wins over the class-level seed list", () => {
  // A stale owl:equivalentClass can leave a seed on the class while no concept
  // resolves to it. The pairing is the answer; the seed list is not consulted
  // once the pairing is present.
  const owlClass = {
    promotedConcepts: [],
    equivalentSeeds: [ORDER_SEED, "https://schema.org/Thing"],
  };
  assert.equal(conceptSeedState(owlClass, ORDER), "not-promoted");
});

test("the unknown state says what is unknown and what to do", () => {
  const message = describeUnknownSeedState();
  assert.match(message, /did not say/);
  assert.match(message, /engagement seed/);
  assert.match(message, /[Rr]eload/);
  assert.doesNotMatch(message, /promoted\./);
});

test("every state is one of the three, and they are distinct", () => {
  const states: ConceptSeedState[] = ["promoted", "not-promoted", "unknown"];
  assert.equal(new Set(states).size, 3);
  const owlClass = { promotedConcepts: [ORDER], equivalentSeeds: [ORDER_SEED] };
  assert.ok(states.includes(conceptSeedState(owlClass, ORDER)));
  assert.ok(states.includes(conceptSeedState(null, ORDER)));
});

test("the per-row label is short and the explanation is not", () => {
  // Pass 1: the long sentence was rendered once per concept row, so a class
  // with three promotable concepts said it three times. The row carries a
  // label; the list carries the explanation.
  const badge = describeUnknownSeedBadge();
  assert.equal(badge, "Seed state unknown");
  assert.ok(badge.length < 30);
  assert.ok(describeUnknownSeedState().length > badge.length * 2);
});

const ALIGNED = "http://ots.local/thesaurus/apqc/10_3";
const UNALIGNED = "http://ots.local/thesaurus/apqc/10_1";
const DC_AGENT = "http://ots.local/thesaurus/dc/Agent";

test("the server's list decides which concepts can be promoted", () => {
  // PB-126: an APQC concept with a curated eTOM alignment is promotable.
  const owlClass = { promotableConcepts: [ALIGNED] };
  assert.equal(isPromotableConcept(owlClass, ALIGNED), true);
  assert.equal(isPromotableConcept(owlClass, UNALIGNED), false);
  // Its answer wins over the URI rule, also when it says "none".
  assert.equal(isPromotableConcept(owlClass, ORDER), false);
  assert.equal(isPromotableConcept({ promotableConcepts: [] }, ORDER), false);
});

test("without the server's list only Schema.org and Dublin Core qualify", () => {
  for (const owlClass of [null, {}, { promotableConcepts: null }]) {
    assert.equal(isPromotableConcept(owlClass, ORDER), true);
    assert.equal(isPromotableConcept(owlClass, DC_AGENT), true);
    assert.equal(isPromotableConcept(owlClass, ALIGNED), false);
  }
});

test("a promoted concept keeps its Demote when the list is missing", () => {
  const owlClass = { promotableConcepts: null, promotedConcepts: [ALIGNED] };
  assert.equal(isPromotableConcept(owlClass, ALIGNED), true);
  assert.equal(isPromotableConcept(owlClass, UNALIGNED), false);
});
