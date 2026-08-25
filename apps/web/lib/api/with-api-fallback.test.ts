import assert from "node:assert/strict";
import { test } from "node:test";

import { BackendApiError } from "@/lib/api/backend";
import { withApiFallback } from "@/lib/api/with-api-fallback";

test("withApiFallback rethrows 401 and does not call fallback", async () => {
  let fallbackCalls = 0;

  await assert.rejects(
    () =>
      withApiFallback(
        async () => {
          throw new BackendApiError("Bearer token required", 401);
        },
        async () => {
          fallbackCalls += 1;
          return "mock";
        },
      ),
    (err: unknown) => err instanceof BackendApiError && err.status === 401,
  );
  assert.equal(fallbackCalls, 0);
});

test("withApiFallback rethrows 403 and does not call fallback", async () => {
  let fallbackCalls = 0;

  await assert.rejects(
    () =>
      withApiFallback(
        async () => {
          throw new BackendApiError("Forbidden", 403);
        },
        async () => {
          fallbackCalls += 1;
          return "mock";
        },
      ),
    (err: unknown) => err instanceof BackendApiError && err.status === 403,
  );
  assert.equal(fallbackCalls, 0);
});

test("withApiFallback uses fallback on status 0", async () => {
  const result = await withApiFallback(
    async () => {
      throw new BackendApiError("network", 0);
    },
    async () => "offline",
  );

  assert.equal(result, "offline");
});

test("withApiFallback uses fallback on 5xx", async () => {
  const result = await withApiFallback(
    async () => {
      throw new BackendApiError("boom", 503);
    },
    async () => "offline",
  );

  assert.equal(result, "offline");
});
