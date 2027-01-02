import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { ORG_THEMES } from "@/lib/constants/org-themes";
import { NOTE_LENGTH } from "@/lib/initiatives/initiative-form";
import {
  fieldsFromPurpose,
  LINES,
  purposeProblem,
  purposeToSave,
} from "@/lib/teleology/purpose";
import type { ClientPurpose, OrgAmbitions } from "@/lib/types";

// PB-109: what the dialog for the client's purpose opens with, and sends.

const nothing = Object.fromEntries(
  ORG_THEMES.map(({ id }) => [id, []]),
) as unknown as OrgAmbitions;
const stored: ClientPurpose = {
  statement: "Warm homes.",
  ambitions: { ...nothing, cost: ["Less rework", "One bill"], ix: ["Calm"] },
  updatedBy: "Pat",
  updatedAt: "2027-01-02T10:00:00+00:00",
};

test("a purpose that is opened and saved is the same purpose", () => {
  const { statement, ambitions, updatedAt } = stored;
  assert.deepEqual(purposeToSave(stored, fieldsFromPurpose(stored)), {
    statement,
    ambitions,
    expectedUpdatedAt: updatedAt,
  });
});

test("the first one says that there was none", () => {
  const fields = fieldsFromPurpose(null);
  assert.equal(fields.statement, "");
  assert.deepEqual(
    purposeToSave(null, { ...fields, statement: " Warm homes. " }),
    {
      statement: "Warm homes.",
      ambitions: nothing,
      expectedUpdatedAt: null,
    },
  );
});

test("each line is one sentence, and an empty line is none", () => {
  for (const { id } of ORG_THEMES) {
    const fields = fieldsFromPurpose(null);
    fields.ambitions[id] = " One \n\n  \nTwo\r\n";
    assert.deepEqual(purposeToSave(null, fields).ambitions, {
      ...nothing,
      [id]: ["One", "Two"],
    });
  }
});

test("what the API would refuse is said before it is sent", () => {
  const said = (statement: string, risk = ""): string | null => {
    const fields = fieldsFromPurpose(null);
    return purposeProblem({
      statement,
      ambitions: { ...fields.ambitions, risk },
    });
  };
  const long = "x".repeat(NOTE_LENGTH);
  assert.equal(said(long, `${long}\n${long}`), null);
  assert.equal(said(" \n "), "Write the purpose first.");
  assert.equal(
    said("Warm homes.", `a\n${long}x`),
    "Enterprise risk management: a line can have at most 500 characters.",
  );
  assert.equal(said("Warm homes.", "a\n".repeat(LINES)), null);
  assert.equal(
    said("Warm homes.", "a\n".repeat(LINES + 1)),
    "Enterprise risk management: at most 20 lines.",
  );
});

test("the limit on the number of lines is the API's", () => {
  const router = readFileSync(
    new URL("../../../../services/api/verdicts_router.py", import.meta.url),
    "utf8",
  );
  assert.match(router, new RegExp(`^LINES = ${LINES}\\b`, "m"));
});
