import assert from "node:assert/strict";
import { test } from "node:test";
import {
  fieldsFromRow,
  fieldsToSave,
  openRow,
  unsavedFields,
} from "@/lib/teleology/open-row";
import type { TeleologyRow } from "@/lib/types";

const row = (over: Partial<TeleologyRow>): TeleologyRow => ({
  id: "r",
  engagementId: "eng",
  streamType: "o2c",
  goals: [],
  gaps: [],
  ambitions: [],
  orgAmbitions: {
    revenue: [],
    cost: [],
    cx: [],
    ttm: [],
    ix: [],
    risk: [],
    brand: [],
  },
  objectives: [],
  approvalStatus: "draft",
  updatedAt: "2026-12-27T00:00:00Z",
  ...over,
});

const sales = row({ id: "o2c-sales", functionUnit: "sales" });
const wide = row({ id: "o2c" });

test("the open row is the picked one, else the stream's own, else its first", () => {
  assert.equal(openRow([sales, wide], "o2c-sales"), sales);
  assert.equal(openRow([sales, wide], null), wide);
  // Picked on another stream, so it is not among this stream's rows.
  assert.equal(openRow([sales, wide], "c2m"), wide);
  assert.equal(openRow([sales], "c2m"), sales);
  assert.equal(openRow([], "c2m"), null);
});

test("an untouched row has nothing to save", () => {
  const stored = row({
    gaps: ["g"],
    objectives: [{ id: "obj-1", statement: "Bill sooner", kpi: null }],
  });
  assert.equal(unsavedFields(stored, fieldsFromRow(stored)), null);
  // A row from before objectives existed shows its goals; that is not an edit.
  const old = row({ goals: ["Bill sooner"], objectives: undefined });
  assert.equal(fieldsFromRow(old).objectives[0].statement, "Bill sooner");
  assert.equal(unsavedFields(old, fieldsFromRow(old)), null);
});

test("a change in any field is unsaved, and all four are sent", () => {
  const stored = row({ gaps: ["g"] });
  const shown = fieldsFromRow(stored);
  const edits = [
    { ...shown, gaps: [] },
    { ...shown, ambitions: ["a"] },
    { ...shown, orgAmbitions: { ...shown.orgAmbitions, cx: ["one call"] } },
    { ...shown, objectives: [{ id: "obj-1", statement: "Ship" }] },
  ];
  for (const edit of edits) {
    assert.deepEqual(unsavedFields(stored, edit), edit);
  }
});

test("an objective with no statement is not sent, and is no change by itself", () => {
  const stored = row({});
  const added = {
    ...fieldsFromRow(stored),
    objectives: [{ id: "obj-1", statement: "  ", kpi: "days" }],
  };
  assert.deepEqual(fieldsToSave(added).objectives, []);
  assert.equal(unsavedFields(stored, added), null);
});
