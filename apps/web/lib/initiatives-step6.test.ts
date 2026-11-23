import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");

function src(rel: string): string {
  return readFileSync(join(root, rel), "utf8");
}

test("Step 6 initiatives page keeps canonical step id and footer-only navigation", () => {
  const page = src("app/engagements/[id]/initiatives/page.tsx");
  const workspace = src("components/initiatives/initiatives-workspace.tsx");
  assert.match(page, /currentStep="initiatives"/);
  assert.match(page, /title="Initiatives"/);
  assert.match(page, /loadedStreamIds/);
  assert.match(page, /streamDisplays/);
  assert.match(page, /enterpriseFunctions/);
  assert.match(workspace, /StatusBanner/);
  assert.match(workspace, /notifyWizardProgressChanged/);
  assert.match(workspace, /StreamChipBar/);
  assert.doesNotMatch(workspace, /Back to alignment/);
  assert.doesNotMatch(page, /Transformation initiatives/);
  const visibleDecl = workspace.indexOf("const visible = useMemo");
  const visibleEffect = workspace.indexOf("}, [visible, selected]);");
  assert.ok(
    visibleDecl !== -1 && visibleEffect !== -1 && visibleDecl < visibleEffect,
    "visible must be initialized before the effect that reads it",
  );
  const shell = src("components/shell/app-shell.tsx");
  assert.match(shell, /h-dvh/);
  assert.match(shell, /min-h-0 flex-1 overflow-auto/);
});
