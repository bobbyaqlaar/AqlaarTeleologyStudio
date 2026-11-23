import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";
import { WORKFLOW_STEPS, adjacentWizardSteps } from "./constants/navigation";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");

function src(rel: string): string {
  return readFileSync(join(root, rel), "utf8");
}

test("7-step linear Consultant Discovery Wizard declares exact locked order", () => {
  assert.deepEqual(
    WORKFLOW_STEPS.map((item) => item.step),
    [
      "scope",
      "current-flow",
      "data-model",
      "target-state",
      "gap-analysis",
      "initiatives",
      "handoff",
    ],
  );
  assert.deepEqual(
    WORKFLOW_STEPS.map((item) => item.number),
    [1, 2, 3, 4, 5, 6, 7],
  );
  assert.equal(adjacentWizardSteps("scope").prev, null);
  assert.equal(adjacentWizardSteps("scope").next?.step, "current-flow");
  assert.equal(adjacentWizardSteps("handoff").prev?.step, "initiatives");
  assert.equal(adjacentWizardSteps("handoff").next, null);
});

test("zero-sidebar shell uses AppHeader + 7-step EngagementStepper + bottom WizardFooter", () => {
  assert.equal(existsSync(join(root, "components/shell/app-sidebar.tsx")), false);
  const shell = src("components/shell/app-shell.tsx");
  const stepper = src("components/shell/engagement-stepper.tsx");
  const overview = src("app/engagements/[id]/page.tsx");
  const settings = src("components/settings/settings-governance-workspace.tsx");

  assert.doesNotMatch(shell, /AppSidebar/);
  assert.match(shell, /AppHeader/);
  assert.match(shell, /WizardFooter/);
  assert.match(stepper, /WORKFLOW_STEPS/);

  // Operational panels moved off Overview into Settings/Governance surface.
  assert.doesNotMatch(overview, /EngagementConfigPanel/);
  assert.doesNotMatch(overview, /AgentSchedulePanel/);
  assert.doesNotMatch(overview, /EngagementExportsCard/);
  assert.match(settings, /EngagementConfigPanel/);
  assert.match(settings, /AgentSchedulePanel/);
  assert.match(settings, /EngagementExportsCard/);
  assert.match(settings, /\/connectors/);
  assert.match(settings, /\/audit/);
});
