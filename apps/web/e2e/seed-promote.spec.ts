import { expect, test } from "@playwright/test";
import { pickOption } from "./lib/demo-recording-flow";

/**
 * Schema.org map → Promote to engagement seeds.
 * Requires API + Fuseki + web (same stack as other e2e).
 */
test("schema map then promote shows Demote", async ({ page }) => {
  const name = `Seed E2E ${Date.now()}`;

  await page.goto("/engagements");
  await page.getByRole("button", { name: "New engagement" }).click();
  await page.locator("#engagement-name").fill(name);
  await page.locator("#engagement-client").fill("Seed Client");
  await page.locator("#engagement-industry").click();
  await pickOption(page, "Cross-industry (APQC)");
  await page.getByRole("button", { name: "Create and open streams" }).click();
  await expect(page).toHaveURL(/\/streams$/);
  const engagementId = page.url().match(/\/engagements\/(eng-[a-f0-9]+)\//)?.[1];
  expect(engagementId).toBeTruthy();

  const o2c = page.locator('[data-slot="card"]').filter({ hasText: "O2C" });
  await o2c.getByRole("button", { name: "Load baseline" }).click();
  await expect(o2c.getByText("Loaded", { exact: true })).toBeVisible();

  await page.goto(`/engagements/${engagementId}/streams/o2c/ontology`);
  await expect(page.getByText("Thesaurus", { exact: true })).toBeVisible({
    timeout: 60_000,
  });

  // Select first class in the tree so Map is enabled
  await page.locator("button").filter({ hasText: /.+/ }).first().click();

  await page.getByRole("combobox").filter({ hasText: /APQC|Schema/ }).click();
  await pickOption(page, "Schema.org");
  await page.getByPlaceholder("Search concepts…").fill("Order");
  const mapButton = page.getByRole("button", { name: "Map" }).first();
  await expect(mapButton).toBeVisible({ timeout: 30_000 });
  await mapButton.click();
  await expect(page.getByText(/Mapped .+ to thesaurus concept\./)).toBeVisible();

  const promote = page.getByRole("button", {
    name: /Promote to engagement seeds/i,
  });
  await expect(promote).toBeVisible({ timeout: 15_000 });
  await promote.click();
  await expect(page.getByText(/Promoted seed/i)).toBeVisible();
  await expect(page.getByRole("button", { name: /^Demote$/i })).toBeVisible();
});
