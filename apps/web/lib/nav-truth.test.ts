import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";
import { workflowStepHref } from "./constants/navigation";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");

function src(rel: string): string {
  return readFileSync(join(root, rel), "utf8");
}

test("current-flow and data-model hrefs use loaded stream and fall back to Step 1", () => {
  assert.equal(
    workflowStepHref("eng-1", "current-flow", "p2p"),
    "/engagements/eng-1/streams/p2p/process",
  );
  assert.equal(
    workflowStepHref("eng-1", "data-model", "p2p"),
    "/engagements/eng-1/streams/p2p/ontology",
  );
  assert.equal(
    workflowStepHref("eng-1", "process", "p2p"),
    "/engagements/eng-1/streams/p2p/process",
  );
  assert.equal(
    workflowStepHref("eng-1", "ontology", "p2p"),
    "/engagements/eng-1/streams/p2p/ontology",
  );
  assert.equal(
    workflowStepHref("eng-1", "current-flow", null),
    "/engagements/eng-1/streams",
  );
  assert.equal(
    workflowStepHref("eng-1", "gap-analysis", "p2p"),
    "/engagements/eng-1/alignment",
  );
  assert.equal(
    workflowStepHref("eng-1", "initiatives", "p2p"),
    "/engagements/eng-1/initiatives",
  );
  assert.equal(
    workflowStepHref("eng-1", "handoff", "p2p"),
    "/engagements/eng-1/review",
  );
});

test("stepper and wizard footer reuse workflowStepHref; nav process path is not hardcoded o2c", () => {
  const nav = src("lib/constants/navigation.ts");
  const stepper = src("components/shell/engagement-stepper.tsx");
  const footer = src("components/shell/wizard-footer.tsx");
  assert.match(nav, /export function firstLoadedStream/);
  assert.match(nav, /export function workflowStepHref/);
  assert.doesNotMatch(nav, /streams\/o2c\/process/);
  assert.doesNotMatch(nav, /streams\/o2c\/ontology/);
  assert.match(stepper, /workflowStepHref/);
  assert.doesNotMatch(stepper, /function stepHref/);
  assert.match(footer, /workflowStepHref/);
});
