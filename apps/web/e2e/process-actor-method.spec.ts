import { expect, test } from "@playwright/test";
import { pickOption } from "./lib/demo-recording-flow";

/**
 * PB-033 — Actor–Method Steps as default Process UX.
 * Requires Postgres + Fuseki + API (same as consultant-flow).
 */
test("process Steps: seed → Apply & check → BPMN tab", async ({ page }) => {
  const engagementName = `AM Process ${Date.now()}`;

  await page.goto("/engagements");
  await page.getByRole("button", { name: "New engagement" }).click();
  await page.locator("#engagement-name").fill(engagementName);
  await page.locator("#engagement-client").fill("AM Client");
  await page.locator("#engagement-industry").click();
  await pickOption(page, "Telecom (TM Forum eTOM)");
  await page.getByRole("button", { name: "Create and open streams" }).click();
  await expect(page).toHaveURL(/\/engagements\/eng-[a-f0-9]+\/streams$/);

  const o2cCard = page
    .locator('[data-slot="card"]')
    .filter({ hasText: "O2C · Order to Cash" });
  await o2cCard.getByRole("button", { name: "Load baseline" }).click();
  await expect(o2cCard.getByText("Loaded", { exact: true })).toBeVisible();

  await o2cCard.getByRole("button", { name: "Edit process" }).click();
  await expect(page).toHaveURL(/\/streams\/o2c\/process$/);

  // Default = Steps (Actor–Method)
  await expect(page.getByRole("button", { name: "Steps", exact: true })).toBeVisible();
  await expect(
    page.getByRole("heading", { name: /Process model/i }),
  ).toBeVisible();

  await page.getByRole("button", { name: "Seed from baseline" }).click();
  await expect(page.getByText(/step/i).first()).toBeVisible({ timeout: 60_000 });

  await page.getByRole("button", { name: /Apply.*check/i }).click();
  await expect(
    page.getByText(/Consistent|issue|warning/i).first(),
  ).toBeVisible({ timeout: 60_000 });

  await page.getByRole("button", { name: "BPMN diagram" }).click();
  await expect(page.locator(".djs-container")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Refresh steps from diagram" }),
  ).toBeVisible();
});
