import { expect, type Page, test } from "@playwright/test";
import {
  confirmO2cAndP2pScope,
  continueTo,
  createEngagementViaUi,
  pickOption,
} from "./lib/demo-recording-flow";
import { API_WRITE, BASELINE_LOAD, UI_SETTLE } from "../lib/testing/budgets";

/** A new engagement, on the ontology page, with the first class selected. */
async function openOntologyWithClass(page: Page): Promise<void> {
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
    timeout: BASELINE_LOAD,
  });

  // Select the first class in the tree so Map is enabled. PB-122: this used to
  // be page.locator("button").filter({ hasText: /.+/ }).first(), which is not
  // the first class — it is the first button on the page with any text, and
  // that is the header's Enterprise functions directory. Clicking it is how
  // this spec found the crash PB-122 fixes. A concept button is the one thing
  // on this screen carrying the ontology URI, so it says so.
  await page
    .getByRole("button", { name: /ots:/ })
    .first()
    .click();
}

/**
 * Schema.org map → Promote to engagement seeds.
 * Requires API + Fuseki + web (same stack as other e2e).
 */
test("schema map then promote shows Demote", async ({ page }) => {
  await openOntologyWithClass(page);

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
  await expect(mapButton).toBeVisible({ timeout: UI_SETTLE });
  await mapButton.click();
  await expect(page.getByText(/Mapped .+ to thesaurus concept\./)).toBeVisible();

  const promote = page.getByRole("button", {
    name: /Promote to engagement seeds/i,
  });
  await expect(promote).toBeVisible({ timeout: UI_SETTLE });
  await promote.click();
  // Assert the state, not the toast. `ontology-workspace.tsx` keeps ONE banner
  // (`:102,109-119`), so an async "Link draft failed: …" from the drafting
  // agent (`:180`) overwrites "Promoted seed for …" (`:389`) — which is exactly
  // what happens on a machine whose LLM has no credit, and it made this
  // assertion fail while the promote had in fact succeeded: the API showed
  // equivalentSeeds ["https://schema.org/Order"] on the concept. The Demote
  // control is the durable evidence, so it is what this asserts.
  await expect(page.getByRole("button", { name: /^Demote$/i })).toBeVisible({
    timeout: API_WRITE,
  });
});

/**
 * PB-126: an APQC concept with a curated eTOM alignment can be promoted, and
 * one without an alignment is mapped but offers no Promote.
 */
test("an aligned APQC concept can be promoted, an unaligned one cannot", async ({
  page,
}) => {
  await openOntologyWithClass(page);
  const promote = page.getByRole("button", {
    name: /Promote to engagement seeds/i,
  });

  const mapConcept = async (label: string): Promise<void> => {
    await page.getByPlaceholder("Search concepts…").fill(label);
    // The result card that names exactly this concept.
    const card = page
      .locator("div.rounded-md")
      .filter({ has: page.getByText(label, { exact: true }) })
      .filter({ has: page.getByRole("button", { name: "Map", exact: true }) });
    await card
      .getByRole("button", { name: "Map", exact: true })
      .click({ timeout: UI_SETTLE });
  };

  await mapConcept("Develop property strategy and long term vision");
  await expect(page.getByText("apqc/10_1_1", { exact: true })).toBeVisible({
    timeout: API_WRITE,
  });
  await expect(promote).toHaveCount(0);

  await mapConcept("Maintain assets");
  await expect(page.getByText("apqc/10_3", { exact: true })).toBeVisible({
    timeout: API_WRITE,
  });
  await expect(promote).toHaveCount(1);
  await promote.click();
  await expect(page.getByRole("button", { name: /^Demote$/i })).toBeVisible({
    timeout: API_WRITE,
  });
  await expect(promote).toHaveCount(0);
});
