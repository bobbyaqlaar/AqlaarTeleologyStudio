import { expect, test } from "@playwright/test";
import {
  confirmO2cAndP2pScope,
  continueTo,
  createEngagementViaUi,
  pickOption,
} from "./lib/demo-recording-flow";
import { UI_SETTLE } from "../lib/testing/budgets";

/**
 * Ask rail on Reality: prompts load; Focus mode switches without losing queue.
 * Requires API + web (same stack as other e2e).
 */
test("reality Ask rail shows prompts; Focus mode works", async ({ page }) => {
  const engagementName = `Ask E2E ${Date.now()}`;

  // S14: was an inline copy of createEngagementViaUi, carrying its own
  // stale "Create and open streams". Four specs held that same copy, so one
  // wrong button name broke all four; the shared helper is now the only
  // place that knows this dialog.
  await createEngagementViaUi(page, {
    name: engagementName,
    client: "Ask Client",
    industry: "Telecom (TM Forum eTOM)",
  });
  const match = page.url().match(/\/engagements\/(eng-[a-f0-9]+)\//);
  const engagementId = match?.[1];
  expect(engagementId).toBeTruthy();

  // S14: this spec carried the same two stale selectors as the shared helper —
  // a `button "Load baseline"` that exists nowhere, and a heading that is only
  // ever a loading line. It now uses the helper and walks to /reality.
  await confirmO2cAndP2pScope(page);

  await continueTo(page, "Continue to Current Flow");
  await continueTo(page, "Continue to Data Model");
  await continueTo(page, "Continue to Target State");
  await continueTo(page, "Continue to Gap Analysis");
  await page
    .getByRole("link", { name: "Compare against the loaded baseline" })
    .click();
  await expect(page).toHaveURL(/\/reality$/);
  await expect(
    page.getByRole("heading", { name: "Reality ↔ Target" }),
  ).toBeVisible({ timeout: UI_SETTLE });
  await expect(page.locator('[data-slot="ask-rail"]')).toBeVisible({
    timeout: UI_SETTLE,
  });
  await expect(page.getByText("Ask", { exact: true }).first()).toBeVisible();

  await page.getByRole("button", { name: "Focus" }).first().click();
  await expect(page.getByText(/Focus ·/)).toBeVisible();
  await page.getByRole("button", { name: "Exit focus" }).click();
  await expect(page.locator('[data-slot="ask-rail"]')).toBeVisible();
});
