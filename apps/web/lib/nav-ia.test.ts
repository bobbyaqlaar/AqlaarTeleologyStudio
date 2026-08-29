import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";
import { ENGAGEMENT_NAV } from "./constants/navigation";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");

function src(rel: string): string {
  return readFileSync(join(root, rel), "utf8");
}

test("nav items keep full set and declare journey vs more", () => {
  const ids = ENGAGEMENT_NAV.map((item) => item.id);
  assert.deepEqual(ids, [
    "overview",
    "streams",
    "process",
    "ontology",
    "teleology",
    "reality",
    "alignment",
    "initiatives",
    "workshop",
    "connectors",
    "review",
    "audit",
  ]);
  assert.deepEqual(
    ENGAGEMENT_NAV.filter((item) => item.group === "journey").map((item) => item.id),
    ["overview", "streams", "process", "ontology", "teleology", "review"],
  );
  assert.deepEqual(
    ENGAGEMENT_NAV.filter((item) => item.group === "more").map((item) => item.id),
    ["reality", "alignment", "initiatives", "workshop", "connectors", "audit"],
  );
});

test("sidebar groups Journey and More; stepper stays", () => {
  const sidebar = src("components/shell/app-sidebar.tsx");
  const stepper = src("components/shell/engagement-stepper.tsx");
  assert.match(sidebar, /Journey/);
  assert.match(sidebar, /More/);
  assert.match(sidebar, /ENGAGEMENT_NAV/);
  assert.match(stepper, /WORKFLOW_STEPS/);
});
