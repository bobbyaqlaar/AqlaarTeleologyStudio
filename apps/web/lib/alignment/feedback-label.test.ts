import assert from "node:assert/strict";
import { test } from "node:test";

import { feedbackScoreLabel } from "./feedback-label";

test("no comments is not labelled as resolved feedback", () => {
  assert.equal(feedbackScoreLabel(0), "No feedback filed");
});

test("filed comments are labelled as resolved feedback", () => {
  assert.equal(feedbackScoreLabel(3), "Feedback resolved");
});
