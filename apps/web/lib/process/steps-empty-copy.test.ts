import assert from "node:assert/strict";
import { test } from "node:test";

import { stepsEmptyCopy } from "./steps-empty-copy";

test("a loaded baseline is not described as having no steps", () => {
  const consultant = stepsEmptyCopy("native", true);
  const stakeholder = stepsEmptyCopy("copied", false);
  assert.equal(consultant.includes("No steps yet"), false);
  assert.equal(stakeholder.includes("No steps yet"), false);
  assert.match(consultant, /Seed it/);
  assert.match(stakeholder, /has not been seeded/);
});

test("a custom process with no steps says there are no steps", () => {
  assert.match(stepsEmptyCopy("custom", true), /No steps yet/);
  assert.match(stepsEmptyCopy("custom", false), /No steps yet/);
});
