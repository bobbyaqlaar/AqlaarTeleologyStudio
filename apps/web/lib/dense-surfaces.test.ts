import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");

function src(rel: string): string {
  return readFileSync(join(root, rel), "utf8");
}

const HEX_OR_OKLCH = /#[0-9a-fA-F]{3,8}|oklch\(/;

test("dense surface chrome names slot, tokens, and stays sans", () => {
  const chrome = src("components/engagements/dense-surface.tsx");
  assert.match(chrome, /data-slot="dense-surface"/);
  assert.match(chrome, /data-slot="dense-surface-header"/);
  assert.match(chrome, /bg-card/);
  assert.match(chrome, /border-border/);
  assert.doesNotMatch(chrome, /font-heading/);
  assert.doesNotMatch(chrome, HEX_OR_OKLCH);
});

test("matrix and BPMN pages compose chrome; canvas and editors stay", () => {
  const teleology = src("components/teleology/teleology-workspace.tsx");
  const process = src("components/process/process-unified-workspace.tsx");
  const table = src("components/teleology/teleology-matrix-table.tsx");
  const editor = src("components/teleology/teleology-row-editor.tsx");
  const canvas = src("components/bpmn/bpmn-editor.tsx");

  assert.match(teleology, /DenseSurfaceChrome/);
  assert.match(teleology, /TeleologyMatrixTable/);
  assert.match(teleology, /TeleologyRowEditor/);
  assert.match(process, /DenseSurfaceChrome/);
  assert.match(process, /ProcessWorkspace/);
  assert.match(process, /BPMN diagram/);

  assert.match(table, /text-sm/);
  assert.match(table, /px-3 py-2/);
  assert.doesNotMatch(editor, /DenseSurfaceChrome/);
  assert.doesNotMatch(canvas, /DenseSurfaceChrome/);
  assert.doesNotMatch(canvas, /data-slot="dense-surface"/);

  for (const body of [teleology, process, table]) {
    assert.doesNotMatch(body, HEX_OR_OKLCH);
  }
});
