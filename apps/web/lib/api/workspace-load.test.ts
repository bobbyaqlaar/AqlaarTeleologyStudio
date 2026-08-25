import assert from "node:assert/strict";
import { test } from "node:test";

import { BackendApiError } from "@/lib/api/backend";
import {
  engagementListView,
  runWorkspaceLoad,
  tolerateNonAuth,
  workspaceLoadKind,
} from "@/lib/api/workspace-load";

test("workspaceLoadKind maps 401 to auth and 5xx to error", () => {
  assert.equal(
    workspaceLoadKind(new BackendApiError("Bearer token required", 401)),
    "auth",
  );
  assert.equal(workspaceLoadKind(new BackendApiError("boom", 503)), "error");
});

test("engagementListView separates auth, error, empty, ready", () => {
  assert.equal(
    engagementListView({ authRequired: true, loadError: false, count: 0 }),
    "auth",
  );
  assert.equal(
    engagementListView({ authRequired: false, loadError: true, count: 0 }),
    "error",
  );
  assert.equal(
    engagementListView({ authRequired: false, loadError: false, count: 0 }),
    "empty",
  );
  assert.equal(
    engagementListView({ authRequired: false, loadError: false, count: 2 }),
    "ready",
  );
});

test("runWorkspaceLoad sets auth on 401 and ok on success", async () => {
  const kinds: string[] = [];
  await runWorkspaceLoad(
    async () => {
      throw new BackendApiError("Bearer token required", 401);
    },
    (kind) => {
      kinds.push(kind);
    },
  );
  assert.deepEqual(kinds, ["auth"]);

  await runWorkspaceLoad(async () => undefined, (kind) => {
    kinds.push(kind);
  });
  assert.deepEqual(kinds, ["auth", "ok"]);
});

test("tolerateNonAuth rethrows 401 and returns fallback on 5xx", async () => {
  await assert.rejects(
    () =>
      tolerateNonAuth(async () => {
        throw new BackendApiError("Bearer token required", 401);
      }, null),
    (err: unknown) => err instanceof BackendApiError && err.status === 401,
  );

  const fallback = await tolerateNonAuth(async () => {
    throw new BackendApiError("boom", 503);
  }, "offline");
  assert.equal(fallback, "offline");

  const ok = await tolerateNonAuth(async () => "live", "offline");
  assert.equal(ok, "live");
});
