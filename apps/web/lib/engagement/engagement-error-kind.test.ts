import assert from "node:assert/strict";
import { test } from "node:test";

import { BackendApiError } from "@/lib/api/backend";
import {
  asServiceFailure,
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

// PB-117(b): every API call on the crashing page returned 200, and the error
// boundary still said "The API did not return this view." A render error and a
// service outage are different facts (`ambiguous-signals`).

test("a render error is not a service outage", () => {
  assert.equal(
    engagementErrorKind(
      new TypeError("Cannot read properties of undefined (reading 'shortLabel')"),
    ),
    "unexpected",
  );
  assert.equal(engagementErrorKind(new Error("boom")), "unexpected");
});

test("a backend failure is still a backend failure", () => {
  // Unchanged: these four are what the boundary already told apart, and
  // "failed" is where "the API did not return this view" is TRUE.
  assert.equal(engagementErrorKind(new BackendApiError("unavailable", 503)), "failed");
  assert.equal(engagementErrorKind(new BackendApiError("teapot", 418)), "failed");
  assert.equal(engagementErrorKind(new BackendApiError("not found", 404)), "missing");
  assert.equal(engagementErrorKind(new BackendApiError("denied", 403)), "denied");
});

// PB-152: what production leaves of a server error is a plain Error with a
// digest. The mark has to survive that, and nothing else may read as an outage.

test("an outage marked on the server is still an outage once redacted", () => {
  const marked = asServiceFailure(new BackendApiError("fetch failed", 0));
  assert.ok(marked instanceof BackendApiError, "the server log lost the original");
  const redacted = Object.assign(new Error("An error occurred"), {
    digest: (marked as Error & { digest?: string }).digest,
  });
  assert.equal(engagementErrorKind(redacted), "failed");
});

test("a redacted error with any other digest is our own crash", () => {
  const redacted = Object.assign(new Error("An error occurred"), {
    digest: "2162145305",
  });
  assert.equal(engagementErrorKind(redacted), "unexpected");
});
