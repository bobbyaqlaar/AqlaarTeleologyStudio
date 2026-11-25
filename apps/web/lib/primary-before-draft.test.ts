import assert from "node:assert/strict";
import { test } from "node:test";

import { primaryBeforeDraft } from "./primary-before-draft";

test("primary is ready while the draft is still running", async () => {
  let releaseDraft: () => void = () => {};
  const draftGate = new Promise<void>((resolve) => {
    releaseDraft = resolve;
  });
  const order: string[] = [];

  const pending = primaryBeforeDraft(
    async () => {
      order.push("primary");
      return "map";
    },
    async () => {
      order.push("draft-start");
      await draftGate;
      throw new Error("provider down");
    },
  );

  const outcome = await Promise.race([
    pending.then((value) => ({ kind: "ready" as const, value })),
    new Promise<{ kind: "blocked" }>((resolve) => {
      setTimeout(() => resolve({ kind: "blocked" }), 50);
    }),
  ]);

  assert.equal(outcome.kind, "ready");
  if (outcome.kind !== "ready") {
    return;
  }
  assert.equal(outcome.value.primary, "map");
  assert.deepEqual(order, ["primary", "draft-start"]);

  releaseDraft();
  assert.equal(await outcome.value.draftSettled, "provider down");
});

test("a draft that throws a non-error still reports a failure", async () => {
  const result = await primaryBeforeDraft(
    async () => 1,
    async () => {
      throw "down";
    },
  );
  assert.equal(result.primary, 1);
  assert.equal(await result.draftSettled, "The draft failed.");
});

test("a finished draft is null, which is not a failure", async () => {
  const result = await primaryBeforeDraft(
    async () => "graph",
    async () => undefined,
  );
  assert.equal(await result.draftSettled, null);
});
