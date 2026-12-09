import { expect, test } from "@playwright/test";
import {
  confirmO2cAndP2pScope,
  continueTo,
  createEngagementViaUi,
  pickOption,
} from "./lib/demo-recording-flow";

/**
 * Schema.org map → Promote to engagement seeds.
 * Requires API + Fuseki + web (same stack as other e2e).
 */
test("schema map then promote shows Demote", async ({ page }) => {
  const name = `Seed E2E ${Date.now()}`;

  // S14: was an inline copy of createEngagementViaUi, carrying its own
  // stale "Create and open streams". Four specs held that same copy, so one
  // wrong button name broke all four; the shared helper is now the only
  // place that knows this dialog.
  await createEngagementViaUi(page, {
    name: name,
    client: "Seed Client",
    industry: "Cross-industry (APQC)",
  });
  const engagementId = page.url().match(/\/engagements\/(eng-[a-f0-9]+)\//)?.[1];
  expect(engagementId).toBeTruthy();

  // S14: the stale `button "Load baseline"` again. Scope is confirmed through
  // the helper, and the ontology page is reached by the wizard's own Continue
  // controls rather than by URL.
  await confirmO2cAndP2pScope(page);

  await continueTo(page, "Continue to Current Flow");
  await continueTo(page, "Continue to Data Model");
  await expect(page).toHaveURL(/\/streams\/o2c\/ontology$/);
  await expect(page.getByText("Thesaurus", { exact: true })).toBeVisible({
    timeout: 60_000,
  });

  // Select first class in the tree so Map is enabled
  await page.locator("button").filter({ hasText: /.+/ }).first().click();

  // Case-insensitive on purpose: this trigger is a bare <SelectValue />
  // (components/ontology/thesaurus-panel.tsx:183-185) and renders the
  // framework's id ("apqc"), not the label ("APQC PCF") its options are listed
  // by — the same nit as the function-unit trigger, declared in Pass 11.
  await page
    .getByRole("combobox")
    .filter({ hasText: /apqc|schema/i })
    .click();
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
