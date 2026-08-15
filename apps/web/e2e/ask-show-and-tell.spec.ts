import { expect, test } from "@playwright/test";
import { pickOption } from "./lib/demo-recording-flow";

/**
 * Ask rail on Reality: prompts load; Focus mode switches without losing queue.
 * Requires API + web (same stack as other e2e).
 */
test("reality Ask rail shows prompts; Focus mode works", async ({ page }) => {
  const engagementName = `Ask E2E ${Date.now()}`;

  await page.goto("/engagements");
  await page.getByRole("button", { name: "New engagement" }).click();
  await page.locator("#engagement-name").fill(engagementName);
  await page.locator("#engagement-client").fill("Ask Client");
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

  await page.goto(`/engagements/${engagementId}/reality`);
  await expect(
    page.getByRole("heading", { name: "Reality ↔ Objectives" }),
  ).toBeVisible();
  await expect(page.locator('[data-slot="ask-rail"]')).toBeVisible({
    timeout: 30_000,
  });
  await expect(page.getByText("Ask", { exact: true }).first()).toBeVisible();

  await page.getByRole("button", { name: "Focus" }).first().click();
  await expect(page.getByText(/Focus ·/)).toBeVisible();
  await page.getByRole("button", { name: "Exit focus" }).click();
  await expect(page.locator('[data-slot="ask-rail"]')).toBeVisible();
});
