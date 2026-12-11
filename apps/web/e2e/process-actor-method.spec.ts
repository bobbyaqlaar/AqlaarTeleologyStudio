import { expect, test } from "@playwright/test";
import {
  confirmO2cAndP2pScope,
  continueTo,
  createEngagementViaUi,
  pickOption,
} from "./lib/demo-recording-flow";
import { BASELINE_LOAD } from "../lib/testing/budgets";

/**
 * PB-033 — Actor–Method Steps as default Process UX.
 * Requires Postgres + Fuseki + API (same as consultant-flow).
 */
test("process Steps: seed → Apply & check → BPMN tab", async ({ page }) => {
  const engagementName = `AM Process ${Date.now()}`;

  // S14: was an inline copy of createEngagementViaUi, carrying its own
  // stale "Create and open streams". Four specs held that same copy, so one
  // wrong button name broke all four; the shared helper is now the only
  // place that knows this dialog.
  await createEngagementViaUi(page, {
    name: engagementName,
    client: "AM Client",
    industry: "Telecom (TM Forum eTOM)",
  });

  // S14: the same stale pair as the shared helper — a `button "Load baseline"`
  // that exists nowhere and a card-level "Edit process" that lives only on the
  // stream page. Scope is confirmed through the helper and the wizard's own
  // footer carries the journey.
  await confirmO2cAndP2pScope(page);

  await continueTo(page, "Continue to Current Flow");
  await expect(page).toHaveURL(/\/streams\/o2c\/process$/);

  // Default = Steps (Actor–Method)
  await expect(page.getByRole("button", { name: "Steps", exact: true })).toBeVisible();
  await expect(
    page.getByRole("heading", { name: /Process model/i }),
  ).toBeVisible();

  await page.getByRole("button", { name: "Seed from baseline" }).click();
  await expect(page.getByText(/step/i).first()).toBeVisible({
    timeout: BASELINE_LOAD,
  });

  await page.getByRole("button", { name: /Apply.*check/i }).click();
  await expect(
    page.getByText(/Consistent|issue|warning/i).first(),
  ).toBeVisible({ timeout: BASELINE_LOAD });

  await page.getByRole("button", { name: "BPMN diagram" }).click();
  await expect(page.locator(".djs-container")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Replace steps from diagram" }),
  ).toBeVisible();
});
