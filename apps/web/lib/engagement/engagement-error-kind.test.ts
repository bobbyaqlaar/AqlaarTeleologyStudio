import assert from "node:assert/strict";
import { test } from "node:test";

import { BackendApiError } from "@/lib/api/backend";
import {
  engagementErrorKind,
  streamDetailAvailability,
} from "./engagement-error-kind";

test("a missing engagement is not a failed load or a denial", () => {
  assert.equal(
    engagementErrorKind(new BackendApiError("Engagement not found", 404)),
    "missing",
  );
  assert.equal(
    engagementErrorKind(new BackendApiError("Outside function-unit scope", 403)),
    "denied",
  );
  assert.equal(
    engagementErrorKind(new BackendApiError("Unauthorized", 401)),
    "auth",
  );
  assert.equal(
    engagementErrorKind(new BackendApiError("unavailable", 503)),
    "failed",
  );
});

test("an unloaded baseline is not a missing stream", () => {
  assert.equal(streamDetailAvailability(undefined), "missing");
  assert.equal(
    streamDetailAvailability({ baselineLoaded: false }),
    "unloaded",
  );
  assert.equal(streamDetailAvailability({ baselineLoaded: true }), "ready");
});
