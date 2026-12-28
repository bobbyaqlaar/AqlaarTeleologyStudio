import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

// Plan S10 of docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md
// — F6's reversible half, and PB-061's confirmation.
//
// Source-text assertions on purpose: `npm test` is `tsx --test` over lib/ with
// no DOM renderer, so nothing here can mount a card and read the rendered
// buttons. What these pin is the status → label binding and the shape of the
// dismiss path. That a label is reachable by keyboard, that Cancel writes
// nothing, and that the restored card re-renders are declared in the review
// record from a real click, never implied by this file.

const root = join(dirname(fileURLToPath(import.meta.url)), "..", "..");

function src(rel: string): string {
  const text = readFileSync(join(root, rel), "utf8");
  // `check-that-fires-on-everything`: a path that resolved to a stub would let
  // every `doesNotMatch` below pass having read nothing.
  assert.ok(text.length > 2000, `${rel} read only ${text.length} chars`);
  return text;
}

/**
 * The statuses a card can hold, read from the ONE place that declares them —
 * `SolutionStatus` in lib/types/index.ts. Parsed rather than re-listed so a
 * fourth status cannot be added without this file noticing.
 */
function solutionStatuses(): string[] {
  const types = src("lib/types/index.ts");
  const decl = types.match(/export type SolutionStatus =([^;]+);/);
  assert.ok(decl, "lib/types/index.ts no longer declares SolutionStatus");
  const found = [...decl[1].matchAll(/"([a-z_]+)"/g)].map((m) => m[1]);
  assert.ok(
    found.length >= 3,
    `parsed ${found.length} statuses from SolutionStatus — the regex has rotted`,
  );
  assert.ok(found.includes("draft"), "SolutionStatus lost its draft state");
  return found;
}

/** The label each non-draft status must offer as its way back. */
const RETURN_LABEL: Record<string, string> = {
  accepted: "Return to draft",
  dismissed: "Restore",
};

test("every status a card can hold offers a next move", () => {
  const card = src("components/initiatives/initiative-card.tsx");

  // F6 itself: this gate hid BOTH controls the moment a card left draft, so an
  // accepted or dismissed initiative had no control at all.
  assert.doesNotMatch(
    card,
    /canEdit && initiative\.status === "draft"/,
    "the card still gates every control on status === draft (F6)",
  );

  // draft keeps the pair it always had. Matched as whole lines of label text,
  // not by indentation, which the added branch changes.
  assert.match(card, /\n\s+Accept\n/, "draft lost Accept");
  assert.match(card, /\n\s+Dismiss\n/, "draft lost Dismiss");

  // The exhaustiveness is carried by the type, not by this test: keying the
  // label map on Exclude<SolutionStatus, "draft"> makes `tsc` fail when a
  // status is added and names no way back. Assert the wiring exists, or the
  // guarantee is imaginary.
  assert.match(
    card,
    /Record<Exclude<SolutionStatus, "draft">, string>/,
    "the label map is not keyed on SolutionStatus, so a new status compiles silently",
  );

  for (const status of solutionStatuses()) {
    if (status === "draft") {
      continue;
    }
    const label = RETURN_LABEL[status];
    assert.ok(
      label,
      `"${status}" is in SolutionStatus and this test names no control for it`,
    );
    assert.ok(
      card.includes(`${status}: "${label}"`),
      `the card does not bind ${status} to "${label}"`,
    );
  }
});

test("dismiss is behind a confirmation", () => {
  const ws = src("components/initiatives/initiatives-workspace.tsx");

  assert.match(ws, /<Dialog\b/, "the workspace wires no Dialog");
  assert.match(
    ws,
    /<DialogTitle>Dismiss this initiative\?<\/DialogTitle>/,
    "no dismiss confirmation title",
  );

  // The card's own onDismiss must open the dialog, not write. Scope to the
  // <InitiativeCard ...> element: StatusBanner has an onDismiss too, and a
  // whole-file grep would read that one.
  const start = ws.indexOf("<InitiativeCard");
  assert.ok(start > 0, "the workspace no longer renders InitiativeCard");
  const element = ws.slice(start, ws.indexOf("/>", start));
  const dismissProp = element.match(/onDismiss=\{[^\n]*\}/);
  assert.ok(dismissProp, "the card is passed no onDismiss");
  assert.doesNotMatch(
    dismissProp[0],
    /handleStatus/,
    "the dismiss click still writes straight from the card",
  );
  // Accept and Restore are not destructive and write straight through; only
  // the dismissal is gated. Assert Restore is wired at all, or F6's other
  // half is untested.
  assert.match(element, /onRestore=/, "the card is passed no onRestore");

  // Exactly one dismissal write in the file, and it sits after the dialog
  // opens. Counted, not `includes`: a second copy on the click path would
  // satisfy a presence check while leaving the control unguarded.
  const writes = ws.match(/handleStatus\(\s*\w+,\s*"dismissed"\)/g) ?? [];
  assert.equal(
    writes.length,
    1,
    `expected one dismissal write, found ${writes.length}`,
  );
  assert.ok(
    ws.indexOf('"dismissed"') > ws.indexOf("<Dialog"),
    "the dismissal write is reachable before the dialog",
  );

  // The body has to say what dismissing costs. It does NOT say "cannot be
  // undone" — after this slice the dismissal IS undoable, and S9's phrase
  // would be a lie here. Since PB-110 the text can be edited too.
  assert.match(ws, /restore it/, "the dialog does not say it can be restored");
  assert.doesNotMatch(
    ws,
    /cannot\s+be edited/,
    "the dialog still says the text cannot be edited",
  );

  // A restore must not report itself as a dismissal (`ambiguous-signals`).
  assert.match(ws, /Restored /, "no banner branch for a restore");
  const restores = ws.match(/handleStatus\(\s*\w+,\s*"draft"\)/g) ?? [];
  assert.equal(
    restores.length,
    1,
    `expected one restore write, found ${restores.length}`,
  );
});
