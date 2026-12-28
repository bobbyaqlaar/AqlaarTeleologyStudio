import assert from "node:assert/strict";
import { test } from "node:test";
import {
  blankFields,
  changedFields,
  fieldsFromInitiative,
  fieldsToSave,
  missingFrom,
  type InitiativeFields,
} from "@/lib/initiatives/initiative-form";
import type { Initiative } from "@/lib/types";

// PB-110: what the initiative form sends, and when it counts as unsaved.

const stored: Initiative = {
  id: "init-1",
  engagementId: "eng-1",
  name: "Shared record",
  narrative: "Two teams, one record.",
  streams: ["p2p", "o2c"],
  functionUnits: ["sales"],
  streamLinks: [],
  consolidates: ["Two intakes"],
  // Not in the themes' own order: the same content must not read as a change.
  orgImpact: { cx: "Faster", revenue: "", cost: "Less rework" },
  horizon: "now",
  status: "draft",
  source: "heuristic",
  editedByPerson: false,
  createdAt: "1",
  updatedAt: "2",
};
const opened = fieldsFromInitiative(stored);
const edit = (patch: Partial<InitiativeFields>) =>
  changedFields(opened, { ...opened, ...patch });

test("an opened initiative that nobody typed in is not unsaved", () => {
  assert.equal(edit({}), null);
  assert.equal(edit({ name: " Shared record " }), null);
  assert.equal(edit({ consolidates: ["Two intakes", "", "  "] }), null);
  assert.equal(edit({ orgImpact: { ...opened.orgImpact, ttm: " " } }), null);
  // Ticking a process off and on again puts it last.
  assert.equal(edit({ streams: ["o2c", "p2p"] }), null);
});

test("an edit sends only the fields that changed, cleaned", () => {
  assert.deepEqual(edit({ narrative: " Corrected. " }), {
    narrative: "Corrected.",
  });
  assert.deepEqual(edit({ streams: ["p2p"], horizon: "later" }), {
    streams: ["p2p"],
    horizon: "later",
  });
  assert.deepEqual(edit({ consolidates: ["Two intakes", " Late invoices "] }), {
    consolidates: ["Two intakes", "Late invoices"],
  });
  assert.deepEqual(edit({ orgImpact: { cost: "Less rework" } }), {
    orgImpact: { cost: "Less rework" },
  });
});

test("a new form starts on the process the page shows, with nothing unsaved", () => {
  const blank = blankFields("o2c");
  assert.deepEqual(blank.streams, ["o2c"]);
  assert.deepEqual(blankFields("").streams, []);
  assert.equal(changedFields(blank, blank), null);
  assert.deepEqual(changedFields(blank, { ...blank, name: "Idea" }), {
    name: "Idea",
  });
  assert.equal(fieldsToSave({ ...blank, name: " Idea " }).name, "Idea");
});

test("a form says what is missing before anything is sent", () => {
  assert.equal(missingFrom(opened), null);
  assert.match(missingFrom({ ...opened, name: "  " }) ?? "", /needs a name/);
  assert.match(
    missingFrom({ ...opened, streams: [] }) ?? "",
    /at least one process/,
  );
});
