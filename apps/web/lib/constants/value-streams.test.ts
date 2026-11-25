import assert from "node:assert/strict";
import { test } from "node:test";

import { BASELINE_TEMPLATES } from "./value-streams";

test("the baseline catalog does not invent process or class counts", () => {
  assert.equal(BASELINE_TEMPLATES.length, 5);
  for (const template of BASELINE_TEMPLATES) {
    assert.equal(Object.hasOwn(template, "processCount"), false);
    assert.equal(Object.hasOwn(template, "ontologyClasses"), false);
  }
});
