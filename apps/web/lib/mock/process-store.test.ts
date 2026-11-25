import assert from "node:assert/strict";
import { test } from "node:test";

import { getTaskSummaries } from "./process-store";

test("a process that was never stored has no fixture tasks", () => {
  const tasks = getTaskSummaries("eng-pb057-unstored", "o2c");
  assert.deepEqual(tasks, []);
});
