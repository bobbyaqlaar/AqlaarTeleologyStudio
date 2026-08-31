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

test("comment thread uses readLoadResult; 401 is auth not empty-only", () => {
  const body = src("components/comments/comment-thread.tsx");
  assert.match(body, /readLoadResult/);
  assert.match(body, /AuthRequiredState/);
  assert.match(body, /Sign in required/);
  assert.match(body, /No comments yet/);
  assert.match(body, /engagementListView/);
  assert.match(body, /loadRequestId/);
  assert.doesNotMatch(body, HEX_OR_OKLCH);
});

test("stepper classifies getProgress via runWorkspaceLoad", () => {
  const body = src("components/shell/engagement-stepper.tsx");
  assert.match(body, /runWorkspaceLoad/);
  assert.match(body, /getProgress/);
  assert.match(body, /AuthRequiredState|Sign in required/);
  assert.match(body, /LoadFailedState/);
  assert.doesNotMatch(body, HEX_OR_OKLCH);
});

test("thesaurus 401 is auth not No concepts found", () => {
  const panel = src("components/ontology/thesaurus-panel.tsx");
  const picker = src("components/process-model/concept-picker.tsx");
  assert.match(panel, /isAuthRequiredError/);
  assert.match(panel, /AuthRequiredState|Sign in required/);
  assert.match(panel, /No concepts found/);
  assert.match(picker, /isAuthRequiredError/);
  assert.doesNotMatch(panel, HEX_OR_OKLCH);
  assert.doesNotMatch(picker, HEX_OR_OKLCH);
});

test("concept picker 401 is AuthRequiredState; 5xx is LoadFailedState", () => {
  const body = src("components/process-model/concept-picker.tsx");
  assert.match(body, /AuthRequiredState/);
  assert.match(body, /LoadFailedState/);
  assert.match(body, /Couldn't load/);
  assert.doesNotMatch(body, HEX_OR_OKLCH);
});

test("production components do not call tolerateNonAuth", () => {
  const files = [
    "components/engagements/create-engagement-dialog.tsx",
    "components/workshop/workshop-workspace.tsx",
    "components/process-model/process-model-workspace.tsx",
    "components/process/process-workspace.tsx",
    "components/ontology/ontology-workspace.tsx",
  ];
  for (const file of files) {
    assert.doesNotMatch(src(file), /tolerateNonAuth\(/);
  }
});

test("workspace-load primary helpers stay in workspace-load.ts", () => {
  const load = src("lib/api/workspace-load.ts");
  assert.match(load, /export async function runWorkspaceLoad/);
  assert.match(load, /export async function readLoadResult/);
});
