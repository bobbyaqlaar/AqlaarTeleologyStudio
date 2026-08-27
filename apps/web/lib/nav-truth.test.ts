import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";
import {
  resolvedLoadedStream,
  workflowStepHref,
} from "./constants/navigation";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");

function src(rel: string): string {
  return readFileSync(join(root, rel), "utf8");
}

test("resolvedLoadedStream matches stepper fallback", () => {
  assert.equal(resolvedLoadedStream(null), "o2c");
  assert.equal(resolvedLoadedStream("p2p"), "p2p");
});

test("process and ontology hrefs use loaded stream", () => {
  assert.equal(
    workflowStepHref("eng-1", "process", "p2p"),
    "/engagements/eng-1/streams/p2p/process",
  );
  assert.equal(
    workflowStepHref("eng-1", "ontology", "p2p"),
    "/engagements/eng-1/streams/p2p/ontology",
  );
  assert.equal(
    workflowStepHref("eng-1", "process", null),
    "/engagements/eng-1/streams/o2c/process",
  );
});

test("stepper and sidebar reuse workflowStepHref; nav process path is not hardcoded o2c", () => {
  const nav = src("lib/constants/navigation.ts");
  const stepper = src("components/shell/engagement-stepper.tsx");
  const sidebar = src("components/shell/app-sidebar.tsx");
  assert.match(nav, /export function resolvedLoadedStream/);
  assert.match(nav, /export function workflowStepHref/);
  assert.match(nav, /streams\/\$\{stream\}\/process/);
  assert.match(nav, /streams\/\$\{stream\}\/ontology/);
  assert.doesNotMatch(nav, /streams\/o2c\/process/);
  assert.doesNotMatch(nav, /streams\/o2c\/ontology/);
  assert.match(stepper, /workflowStepHref/);
  assert.doesNotMatch(stepper, /function stepHref/);
  assert.match(sidebar, /getProgress/);
  assert.match(sidebar, /resolvedLoadedStream|workflowStepHref/);
});
