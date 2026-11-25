import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

import { firstLoadedStream, workflowStepHref } from "./constants/navigation";
import type { Engagement } from "@/lib/types";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");

function src(rel: string): string {
  return readFileSync(join(root, rel), "utf8");
}

function engagementWith(loaded: Array<"o2c" | "p2p">): Engagement {
  const all = ["o2c", "p2p", "c2m"] as const;
  return {
    id: "eng-1",
    name: "Test",
    client: "Test",
    industry: "generic",
    status: "active",
    createdAt: "",
    updatedAt: "",
    valueStreams: all.map((type) => ({
      id: type,
      type,
      baselineId: type,
      baselineLoaded: loaded.includes(type),
      approvalStatus: "draft",
    })),
    functionUnits: [],
    participants: [],
  };
}

test("firstLoadedStream uses engagement get order, not a silent O2C", () => {
  assert.equal(firstLoadedStream(engagementWith(["p2p"])), "p2p");
  assert.equal(firstLoadedStream(engagementWith([])), null);
  assert.equal(firstLoadedStream(engagementWith(["o2c", "p2p"])), "o2c");
});

test("firstLoadedStream does not fall back to a disabled stream", () => {
  const engagement = engagementWith(["o2c", "p2p"]);
  engagement.valueStreams = engagement.valueStreams.map((stream) =>
    stream.type === "o2c" ? { ...stream, enabled: false } : stream,
  );
  assert.equal(firstLoadedStream(engagement), "p2p");
});

test("workflowStepHref does not emit O2C when stream is unknown", () => {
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
    "/engagements/eng-1/streams",
  );
  assert.equal(
    workflowStepHref("eng-1", "ontology", null),
    "/engagements/eng-1/streams",
  );
});

test("zero-sidebar shell and stepper keep honest error states; teleology does not hardcode O2C ontology", () => {
  const shell = src("components/shell/app-shell.tsx");
  const teleology = src("app/engagements/[id]/teleology/page.tsx");
  const stepper = src("components/shell/engagement-stepper.tsx");
  assert.doesNotMatch(shell, /AppSidebar/);
  assert.doesNotMatch(teleology, /streams\/o2c\/ontology/);
  assert.match(teleology, /workflowStepHref|firstLoadedStream/);
  assert.match(stepper, /LoadFailedState/);
  assert.match(stepper, /kind === "error"/);
});

test("required Playwright web does not always reuse an existing server", () => {
  const config = src("playwright.config.ts");
  assert.match(config, /reuseExistingServer:\s*!process\.env\.CI/);
  assert.doesNotMatch(
    config,
    /command: "npm run dev -- -p 3101"[\s\S]*reuseExistingServer:\s*true/,
  );
});

test("product docs do not teach a Dev role switcher", () => {
  const readme = readFileSync(join(root, "..", "..", "README.md"), "utf8");
  const manual = readFileSync(
    join(root, "..", "..", "docs", "UserManual.md"),
    "utf8",
  );
  assert.doesNotMatch(readme, /Dev role switcher/i);
  assert.doesNotMatch(readme, /dev role switcher/i);
  assert.doesNotMatch(manual, /Dev role switcher/i);
  assert.doesNotMatch(manual, /dev role switcher/i);
});
