import { expect, test } from "@playwright/test";
import {
  confirmO2cAndP2pScope,
  continueTo,
  createEngagementViaUi,
  pickOption,
} from "./lib/demo-recording-flow";
import {
  addParticipant,
  type ParticipantInput,
  deleteEngagement,
  demoIdentityHeaders,
} from "./lib/api";
import { endpoint } from "../lib/config/endpoints";
import { API_WRITE, UI_SETTLE } from "../lib/testing/budgets";

const API = endpoint("profiles.e2e.api");

/**
 * Reality ↔ Objectives smoke + function-scoped stakeholder element meta.
 * Requires Postgres + Fuseki + API (same as consultant-flow).
 */
test("reality panes load; stakeholder can edit in-scope element meta", async ({
  page,
  request,
}) => {
  const engagementName = `Reality E2E ${Date.now()}`;

  // S14: was an inline copy of createEngagementViaUi, carrying its own
  // stale "Create and open streams". Four specs held that same copy, so one
  // wrong button name broke all four; the shared helper is now the only
  // place that knows this dialog.
  await createEngagementViaUi(page, {
    name: engagementName,
    client: "Reality Client",
    industry: "Telecom (TM Forum eTOM)",
  });
  const match = page.url().match(/\/engagements\/(eng-[a-f0-9]+)\//);
  const engagementId = match?.[1];
  expect(engagementId).toBeTruthy();

  // S14: the same stale pair as the shared helper — a `button "Load baseline"`
  // that exists nowhere and a card-level "Edit process" that lives only on the
  // stream page. Scope is confirmed through the helper and the wizard's own
  // footer carries the journey.
  await confirmO2cAndP2pScope(page);

  // Consultant tags a sales task so scoped stakeholder can edit systems later.
  await continueTo(page, "Continue to Current Flow");
  await expect(page).toHaveURL(/\/streams\/o2c\/process$/);
  await page.getByRole("button", { name: "BPMN diagram" }).click();
  await expect(page.locator(".djs-container")).toBeVisible();
  // S14: a BPMN step is not a button — bpmn-js renders the diagram as one SVG
  // the accessibility tree exposes as an `img`. The element id is the telecom
  // baseline's own (data/baselines/telecom/o2c.bpmn), as in the shared helper.
  const taskButton = page.locator(
    '.djs-element[data-element-id="Task_etom_EARoot_EA5_EA1_EA2_EA7571"]',
  );
  await expect(taskButton).toBeVisible({ timeout: UI_SETTLE });
  await taskButton.click();
  await page.locator("#function-unit").click();
  await pickOption(page, "Sales");

  // An objective so the objectives pane is non-empty. S14: this spec held the
  // stale step-4 selectors too — there is no "Add goal…" placeholder, no
  // "Save row" button and no "Teleology row saved." banner. Reached by the
  // wizard's own Continue rather than by URL.
  await continueTo(page, "Continue to Data Model");
  await continueTo(page, "Continue to Target State");
  await expect(page).toHaveURL(/\/teleology$/);
  // Pick the stream explicitly. The editor opens on whichever row it defaults
  // to — a run that typed straight into it put the objective on **c2m** while
  // the Reality page reads o2c, which is exactly the kind of silent mismatch
  // this suite exists to catch. The chip is a plain button labelled with the
  // stream's shortLabel (components/streams/stream-chip-bar.tsx:51-58).
  await page.getByRole("button", { name: "O2C", exact: true }).click();
  await page.getByRole("button", { name: "Add objective" }).click();
  const statement = page
    .getByPlaceholder("What outcome are we targeting?")
    .last();
  await statement.fill("Ship orders same day");
  await page.getByRole("button", { name: "Save outcomes" }).click();
  await expect(page.getByText("Target outcomes saved.")).toBeVisible({
    timeout: API_WRITE,
  });

  // Reality workspace three panes, through the Gap Analysis link.
  await continueTo(page, "Continue to Gap Analysis");
  await page
    .getByRole("link", { name: "Compare against the loaded baseline" })
    .click();
  await expect(page).toHaveURL(/\/reality$/);
  await expect(
    page.getByRole("heading", { name: "Reality ↔ Target" }),
  ).toBeVisible({ timeout: UI_SETTLE });
  await expect(page.getByText("Baseline", { exact: true })).toBeVisible();
  await expect(page.getByText("Enterprise reality", { exact: true })).toBeVisible();
  await expect(page.getByText("Objectives", { exact: true })).toBeVisible();
  await expect(page.getByText("Capture completeness")).toBeVisible();
  await expect(page.getByText("Ship orders same day")).toBeVisible();

  // API: stakeholder with sales scope may PATCH systems on sales-tagged element
  const processState = await request.get(
    `${API}/api/v1/process/${engagementId}/o2c`,
  );
  expect(processState.ok()).toBeTruthy();
  const body = (await processState.json()) as {
    elementMeta: Record<string, { functionUnit?: string }>;
  };
  const salesElementId = Object.entries(body.elementMeta).find(
    ([, meta]) => meta.functionUnit === "sales",
  )?.[0];
  expect(salesElementId).toBeTruthy();

  // The scope is the participant record's, so the spec changes the record.
  const consultant = demoIdentityHeaders("consultant");
  const stakeholder = {
    "X-OTS-User-Id": "user-stakeholder-1",
    "X-OTS-User-Name": "Jordan Lee",
    "X-OTS-User-Role": "stakeholder",
  };
  const elementUrl = `${API}/api/v1/process/${engagementId}/o2c/elements/${salesElementId}`;
  const scopedTo = (functionUnits: string[]): ParticipantInput => ({
    userId: stakeholder["X-OTS-User-Id"],
    displayName: stakeholder["X-OTS-User-Name"],
    role: "stakeholder",
    functionUnits,
  });
  const record = {
    apiBase: API,
    headers: consultant,
    engagementId: engagementId!,
  };

  await addParticipant(request, {
    ...record,
    participant: scopedTo(["sales", "finance"]),
  });
  const okPatch = await request.patch(elementUrl, {
    headers: stakeholder,
    data: { systems: ["salesforce"] },
  });
  expect(okPatch.status()).toBe(200);

  // In scope for the element, but not for the unit it would move to.
  const retarget = await request.patch(elementUrl, {
    headers: stakeholder,
    data: { functionUnit: "operations" },
  });
  expect(retarget.status()).toBe(403);

  // The edit that just passed, once sales is off the record.
  await addParticipant(request, {
    ...record,
    participant: scopedTo(["finance"]),
    was: scopedTo(["sales", "finance"]),
  });
  const outOfScope = await request.patch(elementUrl, {
    headers: stakeholder,
    data: { systems: ["salesforce"] },
  });
  expect(outOfScope.status()).toBe(403);

  // As the consultant who created it in the UI.
  await deleteEngagement(request, {
    apiBase: API,
    headers: consultant,
    engagementId: engagementId!,
  });
});
