import assert from "node:assert/strict";
import { test } from "node:test";

import { stepCompleteLabel } from "./step-complete-label";

test("a complete current-flow check names every loaded stream", () => {
  assert.equal(
    stepCompleteLabel("current-flow", "Current Flow", true),
    "Current Flow, complete for every loaded stream in scope",
  );
});

test("an incomplete step does not claim that scope", () => {
  assert.equal(stepCompleteLabel("current-flow", "Current Flow", false), null);
  assert.equal(stepCompleteLabel("scope", "Scope", true), null);
});
