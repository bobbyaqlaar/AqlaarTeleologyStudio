import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");

function src(rel: string): string {
  return readFileSync(join(root, rel), "utf8");
}

function fnBody(source: string, name: string): string {
  const start = source.indexOf(`const ${name}`);
  assert.ok(start >= 0, `missing ${name}`);
  const next = source.indexOf("\n  const ", start + 1);
  const end = next >= 0 ? next : source.length;
  return source.slice(start, end);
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

test("review mutations catch and do not claim success without await completing", () => {
  const body = src("components/review/review-workspace.tsx");
  for (const name of [
    "handleApprove",
    "handleReject",
    "handleResolve",
    "handleSubmitStream",
  ]) {
    const fn = fnBody(body, name);
    assert.match(fn, /catch/);
    assert.match(fn, /finally/);
  }
  const submit = fnBody(body, "handleSubmitStream");
  assert.match(submit, /reviewService\.submitStream/);
  // PB-105: approve and reject refresh the sign-off card too, so the refresh is
  // one helper. A refresh that fails must not read as a change that failed.
  for (const name of ["handleApprove", "handleReject", "handleSubmitStream"]) {
    assert.match(fnBody(body, name), /await refreshSignOff\(\);/, name);
  }
  const refresh = fnBody(body, "refreshSignOff");
  assert.match(refresh, /notifyWizardProgressChanged\(\);/);
  assert.match(refresh, /setEngagement\(await engagementService\.get/);
  assert.match(refresh, /catch \{\s*\/\* the change itself is already saved \*\/\s*\}/);
  // PB-117 renamed the lookup: VALUE_STREAM_META[streamType] threw on a custom
  // stream, streamMetaFor(streamType) does not. What this line pins is
  // unchanged — the success message is set only AFTER the awaited call returns.
  assert.match(
    submit,
    /setStatusMessage\(\s*`\$\{streamMetaFor\(streamType\)\.shortLabel\} submitted for review\.`/,
  );
  assert.match(submit, /catch\s*\(submitError: unknown\)/);
  assert.doesNotMatch(submit, /catch\s*\(refreshError: unknown\)/);
  assert.doesNotMatch(body, HEX_OR_OKLCH);
});

test("process mutations catch; xml change restores previousXml", () => {
  const body = src("components/process/process-workspace.tsx");
  for (const name of [
    "handleAcceptSuggestion",
    "handleDismissSuggestion",
    "handleSetSystems",
    "handleAssignFunction",
  ]) {
    const fn = fnBody(body, name);
    assert.match(fn, /catch/);
    assert.match(fn, /setSaveMessage\(null\)/);
  }
  // Plan S15 — F9 moved this guarantee, it did not drop it. handleXmlChange no
  // longer writes: it hands the command to the coalescer
  // (lib/process/xml-save-coalesce.ts), which holds the trailing window and the
  // in-flight guard. So the three things this test has always demanded — the
  // message cleared before a write, a failure caught, and the ROLLBACK going to
  // a previous XML rather than to the last keystroke — are asserted where they
  // now live. `previousXml` became the coalescer's `acknowledged`, which is the
  // last XML the SERVER took; that is strictly stronger than the local value
  // this test used to name.
  const xml = fnBody(body, "handleXmlChange");
  assert.match(xml, /xmlSavesRef\.current\?\.submit\(xml\)/);

  const write = fnBody(body, "writeXml");
  assert.match(write, /setSaveMessage\(null\)/);

  const failure = fnBody(body, "reportXmlSaveFailure");
  assert.match(failure, /restore\.kind === "restore"/);
  assert.match(failure, /bpmnXml: restore\.xml/);
  assert.match(failure, /setSaveMessage\(message\)/);

  const coalescer = src("lib/process/xml-save-coalesce.ts");
  assert.match(coalescer, /acknowledged = xml;/);
  assert.match(coalescer, /\{ kind: "restore", xml: acknowledged \}/);
  assert.match(coalescer, /\(error: unknown\) => \{/);

  assert.doesNotMatch(body, HEX_OR_OKLCH);
});

test("comment submit catch does not setLoadError true", () => {
  const body = src("components/comments/comment-thread.tsx");
  assert.match(body, /useEffect\(\(\) => \{\s*setSaveError\(null\);\s*if \(!targetId\)/);
  const submit = fnBody(body, "handleSubmit");
  assert.match(submit, /catch/);
  assert.doesNotMatch(submit, /setLoadError\(true\)/);
  assert.match(body, /saveError/);
  assert.match(body, /Could not save/);
  assert.doesNotMatch(body, HEX_OR_OKLCH);
});

test("connector disconnect and mapping update catch", () => {
  const body = src("components/connectors/connectors-workspace.tsx");
  assert.match(fnBody(body, "handleDisconnect"), /catch/);
  assert.match(fnBody(body, "handleMappingUpdate"), /catch/);
  const preview = fnBody(body, "handlePreview");
  assert.match(preview, /catch/);
  assert.match(preview, /finally/);
  assert.match(preview, /Sign in with SSO to preview\./);
  assert.match(preview, /error instanceof Error \? error\.message : "Could not save\."/);
  assert.doesNotMatch(preview, /throw error/);
  const apply = fnBody(body, "handleApply");
  assert.match(apply, /catch/);
  assert.match(apply, /finally/);
  assert.match(apply, /Sign in with SSO to import\./);
  assert.match(apply, /error instanceof Error \? error\.message : "Could not save\."/);
  assert.doesNotMatch(apply, /throw error/);
  assert.doesNotMatch(body, HEX_OR_OKLCH);
});
