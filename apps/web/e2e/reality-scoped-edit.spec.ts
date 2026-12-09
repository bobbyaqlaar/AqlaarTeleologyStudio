import { expect, test } from "@playwright/test";
import { pickOption } from "./lib/demo-recording-flow";
import { endpoint } from "../lib/config/endpoints";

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

  await page.goto("/engagements");
  await page.getByRole("button", { name: "New engagement" }).click();
  await page.locator("#engagement-name").fill(engagementName);
  await page.locator("#engagement-client").fill("Reality Client");
  await page.locator("#engagement-industry").click();
  await pickOption(page, "Telecom (TM Forum eTOM)");
  await page.getByRole("button", { name: "Create and open streams" }).click();
  await expect(page).toHaveURL(/\/engagements\/eng-[a-f0-9]+\/streams$/);
  const match = page.url().match(/\/engagements\/(eng-[a-f0-9]+)\//);
  const engagementId = match?.[1];
  expect(engagementId).toBeTruthy();

  const o2cCard = page
    .locator('[data-slot="card"]')
    .filter({ hasText: "O2C · Order to Cash" });
  await o2cCard.getByRole("button", { name: "Load baseline" }).click();
  await expect(o2cCard.getByText("Loaded", { exact: true })).toBeVisible();

  // Consultant tags a sales task so scoped stakeholder can edit systems later.
  await o2cCard.getByRole("button", { name: "Edit process" }).click();
  await expect(page).toHaveURL(/\/streams\/o2c\/process$/);
  await page.getByRole("button", { name: "BPMN diagram" }).click();
  await expect(page.locator(".djs-container")).toBeVisible();
  const taskButton = page
    .getByRole("button", { name: /Develop Sales Proposal/ })
    .first();
  await taskButton.click();
  await page.locator("#function-unit").click();
  await pickOption(page, "Sales");

  // Teleology goal so objectives pane is non-empty.
  await page.goto(`/engagements/${engagementId}/teleology`);
  await page.getByPlaceholder("Add goal…").fill("Ship orders same day");
  await page.getByPlaceholder("Add goal…").press("Enter");
  await page.getByRole("button", { name: "Save row" }).click();
  await expect(page.getByText("Teleology row saved.")).toBeVisible();

  // Reality workspace three panes
  await page.goto(`/engagements/${engagementId}/reality`);
  await expect(
    page.getByRole("heading", { name: "Reality ↔ Objectives" }),
  ).toBeVisible();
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

  const okPatch = await request.patch(
    `${API}/api/v1/process/${engagementId}/o2c/elements/${salesElementId}`,
    {
      headers: {
        "Content-Type": "application/json",
        "X-OTS-User-Id": "user-stakeholder-1",
        "X-OTS-User-Name": "Jordan Lee",
        "X-OTS-User-Role": "stakeholder",
        "X-OTS-Function-Units": "sales,finance",
      },
      data: { systems: ["salesforce"] },
    },
  );
  expect(okPatch.status()).toBe(200);

  // Stakeholder without sales cannot retarget to operations
  const denyPatch = await request.patch(
    `${API}/api/v1/process/${engagementId}/o2c/elements/${salesElementId}`,
    {
      headers: {
        "Content-Type": "application/json",
        "X-OTS-User-Id": "user-stakeholder-1",
        "X-OTS-User-Name": "Jordan Lee",
        "X-OTS-User-Role": "stakeholder",
        "X-OTS-Function-Units": "finance",
      },
      data: { functionUnit: "operations" },
    },
  );
  expect(denyPatch.status()).toBe(403);

  // Cleanup
  await request.delete(
    `${API}/api/v1/engagements/${engagementId}`,
    {
      headers: {
        "X-OTS-User-Id": "user-consultant-1",
        "X-OTS-User-Name": "Alex Morgan",
        "X-OTS-User-Role": "consultant",
      },
    },
  );
});
