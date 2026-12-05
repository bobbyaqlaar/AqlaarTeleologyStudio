import assert from "node:assert/strict";
import { test } from "node:test";

import {
  BASELINE_TEMPLATES,
  streamMetaFor,
  titleFromCustomSlug,
  VALUE_STREAM_META,
} from "./value-streams";

test("the baseline catalog does not invent process or class counts", () => {
  assert.equal(BASELINE_TEMPLATES.length, 5);
  for (const template of BASELINE_TEMPLATES) {
    assert.equal(Object.hasOwn(template, "processCount"), false);
    assert.equal(Object.hasOwn(template, "ontologyClasses"), false);
  }
});

// PB-117: VALUE_STREAM_META is a Record over the five canonical families, and
// ValueStream.type is an open string ("Canonical stream family or `custom-*`
// slug", lib/types/index.ts:67). Indexing one with the other returned
// undefined and crashed the sign-off screen.

test("a canonical stream keeps its own meta", () => {
  for (const type of ["o2c", "p2p", "c2m", "h2r", "t2r"] as const) {
    assert.deepEqual(streamMetaFor(type), VALUE_STREAM_META[type]);
  }
});

test("a custom stream gets a real label instead of a crash", () => {
  const meta = streamMetaFor("custom-claims-intake");
  // The crash this replaces: `VALUE_STREAM_META["custom-claims-intake"]` is
  // undefined, and `.shortLabel` on it throws.
  assert.equal(meta.label, "Claims Intake");
  assert.equal(meta.shortLabel, "Claims Intake");
  assert.match(meta.description, /custom/i);
  // Never undefined, never empty: an empty label reads as "no name", which is
  // a different fact from "named by the engagement" (`failure-is-not-a-result`).
  for (const value of [meta.label, meta.shortLabel, meta.description]) {
    assert.equal(typeof value, "string");
    assert.ok(value.length > 0);
  }
});

test("an unrecognisable id still yields a string, never undefined", () => {
  for (const id of ["", "custom-", "not-a-stream", "O2C"]) {
    const meta = streamMetaFor(id);
    assert.equal(typeof meta.label, "string");
    assert.equal(typeof meta.shortLabel, "string");
    assert.equal(typeof meta.description, "string");
  }
});

test("the custom-slug title is one definition, shared", () => {
  assert.equal(titleFromCustomSlug("custom-claims-intake"), "Claims Intake");
  assert.equal(titleFromCustomSlug("custom-partner_onboarding"), "Partner Onboarding");
});
