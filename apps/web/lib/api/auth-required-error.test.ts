import assert from "node:assert/strict";
import { test } from "node:test";
import { BackendApiError } from "@/lib/api/backend";
import { isAuthRequiredError } from "./auth-required-error";

test("matches BackendApiError auth statuses", () => {
  assert.equal(
    isAuthRequiredError(new BackendApiError("Forbidden", 403)),
    true,
  );
  assert.equal(
    isAuthRequiredError(new BackendApiError("Unauthorized", 401)),
    true,
  );
});

test("matches auth-like messages", () => {
  assert.equal(isAuthRequiredError(new Error("Bearer token required")), true);
  assert.equal(isAuthRequiredError(new Error("Unauthorized access")), true);
});

test("ignores non-auth errors", () => {
  assert.equal(isAuthRequiredError(new Error("Network exploded")), false);
  assert.equal(isAuthRequiredError("401"), false);
});
