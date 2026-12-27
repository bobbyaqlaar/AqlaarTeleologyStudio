import {
  expect,
  test,
  type APIRequestContext,
  type Page,
} from "@playwright/test";
import {
  createEngagement,
  deleteEngagement,
  demoIdentityHeaders,
} from "./lib/api";
import { endpoint } from "../lib/config/endpoints";
import { MODEL_STEP } from "../lib/testing/budgets";
import type { TeleologyMatrix, TeleologyRow } from "../lib/types";

/**
 * Target State: the editor is on the stream the page shows (PB-144), and
 * "Draft with AI" loses nothing typed in it (PB-147). On the stub model.
 */

const API = endpoint("profiles.e2e.api");
const headers = demoIdentityHeaders("consultant");
const DRAFT_URL = "**/draft-teleology";
const ROW_URL = "**/api/v1/teleology/*/rows/*";

let engagementId: string;

test.beforeEach(async ({ page, request }) => {
  engagementId = await createEngagement(request, {
    apiBase: API,
    headers,
    name: `Target State draft ${Date.now()}`,
  });
  // The first read of a stream creates the map the drafting agent needs.
  const map = await request.get(`${API}/api/v1/process/${engagementId}/o2c`, {
    headers,
  });
  expect(map.status()).toBe(200);
  await page.goto(`/engagements/${engagementId}/teleology`);
  await expect(draftButton(page)).toBeVisible();
});

test.afterEach(async ({ request }) => {
  await deleteEngagement(request, { apiBase: API, headers, engagementId });
});

const draftButton = (page: Page) =>
  page.getByRole("button", { name: "Draft with AI" });
const editorTitle = (page: Page, name: string) =>
  page.getByRole("heading", { level: 3, name, exact: true });
const gap = (page: Page, text: string) =>
  page.getByRole("button", { name: `Remove ${text}`, exact: true });

async function addGap(page: Page, text: string): Promise<void> {
  await page.getByPlaceholder("Add gap…").fill(text);
  await page.getByPlaceholder("Add gap…").press("Enter");
  await expect(gap(page, text)).toBeVisible();
}

/** What is stored, not only what is still on the screen. */
async function storedRows(request: APIRequestContext): Promise<TeleologyRow[]> {
  const reply = await request.get(`${API}/api/v1/teleology/${engagementId}`, {
    headers,
  });
  expect(reply.status()).toBe(200);
  return ((await reply.json()) as TeleologyMatrix).rows;
}

/** O2C by its chip, so these tests do not rest on which row opens first. */
async function openO2c(page: Page): Promise<void> {
  await page.getByRole("button", { name: "O2C", exact: true }).click();
  await expect(editorTitle(page, "Order to Cash")).toBeVisible();
}

test("the editor opens on the stream the page shows", async ({ page }) => {
  await expect(page.getByText("1 row · Order to Cash")).toBeVisible();
  await expect(editorTitle(page, "Order to Cash")).toBeVisible();
});

test("a draft saves what is typed in the editor first", async ({
  page,
  request,
}) => {
  await openO2c(page);
  await addGap(page, "Typed and not saved");
  await page.getByPlaceholder("Add ambition…").fill("Half typed");
  await draftButton(page).click();

  await expect(
    page.getByText(/^Your changes were saved\. AI drafted 1 row/),
  ).toBeVisible({ timeout: MODEL_STEP });
  await expect(gap(page, "Typed and not saved")).toBeVisible();
  await expect(page.getByPlaceholder("Add ambition…")).toHaveValue(
    "Half typed",
  );

  // The typed gap, then the drafted one, on this row only.
  const rows = await storedRows(request);
  const row = rows.find((item) => item.streamType === "o2c");
  expect(row?.gaps).toHaveLength(2);
  expect(row?.gaps[0]).toBe("Typed and not saved");
  expect(row?.gaps[1]).toMatch(/^\[stub\]/);
  expect(row?.ambitions).toHaveLength(1);
  expect(rows.filter((item) => item.gaps.length > 0)).toHaveLength(1);

  // Nothing typed since, so nothing to save and nothing claimed.
  await draftButton(page).click();
  await expect(page.getByText(/^AI drafted 1 row/)).toBeVisible({
    timeout: MODEL_STEP,
  });
});

test("nothing is drafted when the typed text cannot be saved", async ({
  page,
}) => {
  await openO2c(page);
  await addGap(page, "Typed and not saved");
  let drafts = 0;
  await page.route(DRAFT_URL, (route) => {
    drafts += 1;
    return route.continue();
  });
  await page.route(ROW_URL, (route) =>
    route.request().method() === "PATCH"
      ? route.fulfill({ status: 500, json: { detail: "disk full" } })
      : route.continue(),
  );
  await draftButton(page).click();

  await expect(
    page.getByText(/^Your changes could not be saved, so nothing was drafted/),
  ).toBeVisible();
  await expect(gap(page, "Typed and not saved")).toBeVisible();
  await expect(draftButton(page)).toBeEnabled();
  expect(drafts).toBe(0);
});

test("the editor is locked while a draft runs, and a failed draft loses nothing", async ({
  page,
  request,
}) => {
  await openO2c(page);
  await addGap(page, "Typed and not saved");
  // Drafting another stream reloads this row too, so its edits are saved first.
  await page.getByRole("button", { name: "P2P", exact: true }).click();
  await expect(editorTitle(page, "Procure to Pay")).toBeVisible();
  let answer = (): void => undefined;
  const asked = new Promise<void>((resolve) => {
    answer = resolve;
  });
  await page.route(DRAFT_URL, async (route) => {
    await asked;
    await route.fulfill({ status: 502, json: { detail: "model down" } });
  });
  await draftButton(page).click();

  // Text typed now would be lost when the answer replaces the row.
  await expect(page.getByPlaceholder("Add gap…")).toBeHidden();
  await expect(
    page.getByRole("button", { name: "Save outcomes" }),
  ).toBeDisabled();
  answer();

  await expect(
    page.getByText(/^Your changes were saved\. Drafting failed/),
  ).toBeVisible();
  await expect(page.getByPlaceholder("Add gap…")).toBeVisible();
  await openO2c(page);
  await expect(gap(page, "Typed and not saved")).toBeVisible();
  // On the row it was typed on, not on the one that was open.
  const withGaps = (await storedRows(request)).filter(
    (item) => item.gaps.length > 0,
  );
  expect(withGaps.map((item) => [item.streamType, item.gaps])).toEqual([
    ["o2c", ["Typed and not saved"]],
  ]);
});
