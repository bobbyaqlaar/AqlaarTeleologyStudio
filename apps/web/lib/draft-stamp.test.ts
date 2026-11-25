import assert from "node:assert/strict";
import { test } from "node:test";

import {
  claimDraftRun,
  createDraftStampStore,
  type DraftStampStorage,
} from "./draft-stamp";

function memoryStorage(): DraftStampStorage & { values: Map<string, string> } {
  const values = new Map<string, string>();
  return {
    values,
    getItem(key: string): string | null {
      return values.get(key) ?? null;
    },
    setItem(key: string, value: string): void {
      values.set(key, value);
    },
  };
}

test("a second claim inside the window does not start another draft", () => {
  const store = createDraftStampStore(memoryStorage());
  assert.equal(claimDraftRun("ontology-links:eng:p2p", 1_000, 60_000, store), true);
  assert.equal(claimDraftRun("ontology-links:eng:p2p", 30_000, 60_000, store), false);
  assert.equal(claimDraftRun("ontology-links:eng:p2p", 61_000, 60_000, store), true);
});

test("a new store reads the stamp a reload would see", () => {
  const storage = memoryStorage();
  const first = createDraftStampStore(storage);
  assert.equal(claimDraftRun("ontology-links:eng:o2c", 5_000, 60_000, first), true);

  const reloaded = createDraftStampStore(storage);
  assert.equal(claimDraftRun("ontology-links:eng:o2c", 10_000, 60_000, reloaded), false);
});

test("a full store still claims the draft in memory", () => {
  const storage: DraftStampStorage = {
    getItem(): string | null {
      return null;
    },
    setItem(): void {
      throw new Error("quota");
    },
  };
  const store = createDraftStampStore(storage);
  assert.equal(claimDraftRun("k", 1, 60_000, store), true);
  assert.equal(claimDraftRun("k", 2, 60_000, store), false);
});
