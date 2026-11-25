import assert from "node:assert/strict";
import { test } from "node:test";

import {
  consultantAcceptedStatus,
  reviewStatusLabel,
  summariseReviewStatuses,
} from "./queue-status";

test("a consultant-accepted draft is not the approved status", () => {
  assert.equal(consultantAcceptedStatus(), "accepted");
  assert.equal(reviewStatusLabel("accepted"), "Consultant accepted");
  assert.equal(reviewStatusLabel("approved"), "approved");
});

test("accepted rows are not added to the approved count", () => {
  const summary = summariseReviewStatuses([
    "approved",
    "accepted",
    "accepted",
    "in_review",
  ]);
  assert.equal(summary.approved, 1);
  assert.equal(summary.accepted, 2);
  assert.equal(summary.inReview, 1);
});
