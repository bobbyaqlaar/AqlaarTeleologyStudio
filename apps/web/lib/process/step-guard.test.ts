import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

// Plan S11 — F2, containment half. The server decides whether a step edit
// would flatten the stored diagram (process_model_router.py's
// bpmn_non_representable_nodes, pinned by test_bpmn_step_guard.py); this file
// pins that the SCREEN acts on the answer. Source-text assertions: `npm test`
// is `tsx --test` over lib/ with no DOM renderer, so nothing here can render
// the workspace and read a disabled attribute. That a blocked control is
// visibly disabled, and that the reason is on screen beside it, is declared in
// the review record from a real diagram with a gateway in it.

const root = join(dirname(fileURLToPath(import.meta.url)), "..", "..");

function src(rel: string): string {
  const text = readFileSync(join(root, rel), "utf8");
  assert.ok(text.length > 2000, `${rel} read only ${text.length} chars`);
  return text;
}

const WORKSPACE = "components/process-model/process-model-workspace.tsx";

test("the steps list carries the server's verdict on its own editability", () => {
  const types = src("lib/types/index.ts");
  assert.match(types, /stepsEditable: boolean;/);
  assert.match(types, /stepsBlockedReason: string \| null;/);

  const ws = src(WORKSPACE);
  assert.match(
    ws,
    /const stepWritesBlocked = model !== null && !model\.stepsEditable;/,
    "the workspace does not read stepsEditable",
  );
  assert.match(
    ws,
    /const stepsDisabled = busy \|\| stepWritesBlocked;/,
    "blocked is not folded into the disabled state",
  );
});

test("a blocked steps list says why, and only the step controls go dead", () => {
  const ws = src(WORKSPACE);

  // Named one by one, NOT counted. A count threshold passes while any single
  // control is still on bare `busy` — a mutation that put the step-delete
  // trigger back survived exactly that assertion before this was written.
  const STEP_WRITES = [
    "onClick={seed}", // seed-from-baseline runs _seed_from_tasks
    "moveStep(step, -1)",
    "moveStep(step, 1)",
    "setPendingDeleteStep({",
    "setOutputBinding(step, p.name, v)", // the free-text output field
    "setOutputBinding(\n", // the "Apply fix: rename output" button
    "fixByBind(step, p.input as string, v)",
    "fixByGlobal(step, p)",
    "const target = pendingDeleteStep;", // the confirm that deletes
  ];
  for (const needle of STEP_WRITES) {
    const at = ws.indexOf(needle);
    assert.ok(at > 0, `${needle} is gone — this list has rotted`);
    // The control's own props sit just above its handler.
    const window = ws.slice(Math.max(0, at - 260), at);
    assert.ok(
      window.includes("stepsDisabled"),
      `${needle} is not gated on stepsDisabled`,
    );
    assert.doesNotMatch(
      window,
      /disabled=\{busy\}/,
      `${needle} is still on bare busy`,
    );
  }
  assert.ok(
    ws.includes("busy={stepsDisabled}"),
    "the add-step form is not gated",
  );

  // Globals do NOT regenerate the diagram: add_global and delete_global never
  // call _persist_generated_bpmn. Blocking them would be over-correction, so
  // assert the panel is still on plain busy.
  assert.match(
    ws,
    /<GlobalsPanel\n\s+model=\{model\}\n\s+canEdit=\{canEdit\}\n\s+busy=\{busy\}/,
    "the globals panel was disabled too — globals cannot flatten anything",
  );

  // A disabled control with no reason is the defect, not the fix.
  assert.match(ws, /stepWritesBlocked \? \(/, "no blocked branch is rendered");
  assert.match(ws, /model\?\.stepsBlockedReason/, "the reason is never shown");
  assert.match(
    ws,
    /variant="warning"/,
    "the blocked state does not render as a warning",
  );
});

test("the tab caption says both tabs write, not that there are two views", () => {
  const unified = src("components/process/process-unified-workspace.tsx");
  assert.doesNotMatch(
    unified,
    /Steps for actors and dataflow/,
    "the caption still reads as two views of one diagram",
  );
  assert.match(unified, /Both tabs write the stored diagram/);
  assert.match(unified, /regenerates\n\s+it as a straight line/);
});
