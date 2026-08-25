import assert from "node:assert/strict";
import { test } from "node:test";

import { BackendApiError } from "@/lib/api/backend";
import {
  engagementListView,
  readLoadResult,
  runWorkspaceLoad,
  tolerateNonAuth,
  workspaceKindForPayload,
  workspaceLoadKind,
} from "@/lib/api/workspace-load";

test("workspaceLoadKind maps 401 to auth and 5xx to error", () => {
  assert.equal(workspaceLoadKind(new BackendApiError("nope", 401)), "auth");
  assert.equal(workspaceLoadKind(new BackendApiError("nope", 403)), "auth");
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

  await runWorkspaceLoad(
    async () => {
      throw new BackendApiError("boom", 503);
    },
    (kind) => {
      kinds.push(kind);
    },
  );
  assert.deepEqual(kinds, ["auth", "ok", "error"]);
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

  await assert.rejects(
    () =>
      tolerateNonAuth(async () => {
        throw new BackendApiError("forbidden", 403);
      }, "offline"),
    (err: unknown) => err instanceof BackendApiError && err.status === 403,
  );
});

test("workspaceKindForPayload keeps auth/error and treats missing payload as error", () => {
  assert.equal(workspaceKindForPayload("auth", false), "auth");
  assert.equal(workspaceKindForPayload("error", true), "error");
  assert.equal(workspaceKindForPayload("ok", true), "ok");
  assert.equal(workspaceKindForPayload("ok", false), "error");
});

test("readLoadResult sets loadError on 5xx and authRequired on 401", async () => {
  const down = await readLoadResult(async () => {
    throw new BackendApiError("boom", 503);
  });
  assert.deepEqual(down, {
    authRequired: false,
    loadError: true,
    items: [],
  });

  const denied = await readLoadResult(async () => {
    throw new BackendApiError("nope", 401);
  });
  assert.deepEqual(denied, {
    authRequired: true,
    loadError: false,
    items: [],
  });

  const ready = await readLoadResult(async () => [{ id: "1" }]);
  assert.deepEqual(ready, {
    authRequired: false,
    loadError: false,
    items: [{ id: "1" }],
  });
});
