import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

const root = join(dirname(fileURLToPath(import.meta.url)), "..", "..");

function src(rel: string): string {
  const text = readFileSync(join(root, rel), "utf8");
  // So a moved or emptied file cannot pass the assertions below vacuously
  // (`test-that-cannot-fail`). Both files are well over 400 lines today.
  assert.ok(text.length > 10000, `${rel} read as ${text.length} chars`);
  return text;
}

const PROCESS = "components/process/process-workspace.tsx";
const PROCESS_MODEL = "components/process-model/process-model-workspace.tsx";

/**
 * Every call that destroys captured work on the process screens, with the file
 * that owns it. `seedFromProcess` reaches `_seed_from_tasks`
 * (services/api/process_model_router.py:720, called at :835 and :865), which
 * deletes every ProcessStepRow for the stream, then the MethodRows those steps
 * used, then those methods' MethodParamRows.
 */
const DESTRUCTIVE: { file: string; call: string }[] = [
  { file: PROCESS, call: "processModelService.seedFromProcess(" },
  { file: PROCESS_MODEL, call: "processModelService.deleteStep(" },
  { file: PROCESS_MODEL, call: "processModelService.deleteGlobal(" },
];

/**
 * How much text before a call counts as "the handler it sits in". A click
 * handler that calls straight through — `onClick={() => svc.deleteStep(...)}`,
 * with or without line breaks — keeps `onClick` well inside this window.
 */
const HANDLER_WINDOW = 160;

test("every destructive process control is behind a confirm dialog", () => {
  // LIMIT, stated rather than implied (`gate-integrity`): `npm test` is
  // `tsx --test` over lib/ with no DOM renderer, so nothing here can mount
  // either screen and open a dialog. This asserts the two facts a text read
  // can hold honestly — the file wires a Dialog, and no destructive call is
  // reachable straight from a click. That the Dialog is the one wrapping THIS
  // control was verified by reading the source and by clicking both screens;
  // see Pass 6 of .agent-rfc/reviews/workshop-journey-remediation.md.
  for (const file of [PROCESS, PROCESS_MODEL]) {
    const text = src(file);
    assert.match(text, /<Dialog\b/, `${file} wires no Dialog`);
    assert.ok(
      text.includes("cannot be undone"),
      `${file}'s dialog does not say the loss cannot be undone`,
    );
  }

  const wiredToAClick: string[] = [];
  for (const { file, call } of DESTRUCTIVE) {
    const text = src(file);
    assert.ok(text.includes(call), `${file} no longer calls ${call}`);
    let at = text.indexOf(call);
    while (at !== -1) {
      const before = text.slice(Math.max(0, at - HANDLER_WINDOW), at);
      if (before.includes("onClick")) {
        wiredToAClick.push(`${file}: ${call}`);
      }
      at = text.indexOf(call, at + 1);
    }
  }
  assert.deepEqual(
    wiredToAClick,
    [],
    `destroys captured work straight from a click, with no confirm: ${wiredToAClick.join(", ")}`,
  );
});

test("the button says replace, not refresh", () => {
  const text = src(PROCESS);
  // "Refresh" promises a reload and performs a wipe (`docs-match-behaviour`).
  // The dialog TITLE is the same words with a question mark, so counting the
  // bare phrase alone would be satisfied by the title even if the button said
  // something else. Subtract the title's occurrences to isolate the control.
  const phrase = /Replace steps from diagram/g;
  const title = /Replace steps from diagram\?/g;
  const onTheControl =
    (text.match(phrase)?.length ?? 0) - (text.match(title)?.length ?? 0);
  assert.ok(
    onTheControl >= 1,
    `no control is labelled "Replace steps from diagram" (${onTheControl} non-title occurrences)`,
  );
  assert.ok(
    !text.includes("Refresh steps from diagram"),
    "the control still says Refresh steps from diagram",
  );
});
