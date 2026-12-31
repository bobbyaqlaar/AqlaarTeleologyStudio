import assert from "node:assert/strict";
import { test } from "node:test";
import { BackendApiError } from "@/lib/api/backend";
import { writeFailure } from "./write-failure";

const kind = (status: number): string =>
  writeFailure(new BackendApiError("x", status)).kind;

test("each reason a change was not saved reads differently", () => {
  assert.deepEqual([403, 409, 422].map(kind), ["refused", "refused", "refused"]);
  assert.equal(kind(404), "missing");
  assert.equal(kind(401), "signed-out");
  assert.deepEqual([0, 500, 503].map(kind), [
    "unavailable",
    "unavailable",
    "unavailable",
  ]);
  assert.equal(writeFailure(new TypeError("boom")).kind, "unavailable");
  const messages = [409, 404, 401, 0].map(
    (status) => writeFailure(new BackendApiError("x", status)).message,
  );
  assert.equal(new Set(messages).size, 4);
});

test("a refusal carries the API's reason, and an outage claims nothing", () => {
  const refused = writeFailure(new BackendApiError("They are here already", 409));
  assert.equal(refused.message, "Not saved: They are here already.");
  const lost = writeFailure(new BackendApiError("Failed to fetch", 0));
  assert.match(lost.message, /may not have been saved/);
  assert.doesNotMatch(lost.message, /Failed to fetch|^Not saved/);
});

test("a caller names what is missing, and no reason ends in two full stops", () => {
  const gone = writeFailure(new BackendApiError("x", 404), "it was removed");
  assert.equal(gone.message, "Not saved: it was removed.");
  const taken = writeFailure(new BackendApiError("Choose another.", 409));
  assert.equal(taken.message, "Not saved: Choose another.");
});
