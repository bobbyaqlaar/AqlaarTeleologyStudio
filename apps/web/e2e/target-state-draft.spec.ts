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
import { pickOption } from "./lib/demo-recording-flow";
import { endpoint } from "../lib/config/endpoints";
import { MODEL_STEP } from "../lib/testing/budgets";
import type { TeleologyMatrix, TeleologyRow } from "../lib/types";

/**
 * Target State: the editor is on the stream the page shows (PB-144), and no
 * action on the page loses what is typed in it: drafting (PB-147), and
 * submitting, resetting, adding or picking a row (PB-148). Nor does leaving
 * the page (PB-149). The page answers where it was clicked (PB-150). On the
 * stub model.
 */

const API = endpoint("profiles.e2e.api");
const headers = demoIdentityHeaders("consultant");
const DRAFT_URL = "**/draft-teleology";
const ROW_URL = "**/api/v1/teleology/*/rows/*";
const STATUS_URL = "**/api/v1/teleology/*/rows/*/status";
const ROWS_URL = "**/api/v1/teleology/*/rows";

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

async function storedGaps(request: APIRequestContext): Promise<unknown[]> {
  return (await storedRows(request))
    .filter((row) => row.gaps.length > 0)
    .map((row) => [row.streamType, row.functionUnit ?? null, row.gaps]);
}

async function failSaves(page: Page): Promise<void> {
  await page.route(ROW_URL, (route) =>
    route.request().method() === "PATCH"
      ? route.fulfill({ status: 500, json: { detail: "disk full" } })
      : route.continue(),
  );
}

const continueLink = (page: Page) =>
  page.getByRole("link", { name: "Continue to Gap Analysis" });
const NEXT_PAGE = /\/alignment$/;

/** Holds every row save until `release`, and counts them. */
async function holdSaves(
  page: Page,
): Promise<{ count: () => number; release: () => void }> {
  let sent = 0;
  let release = (): void => undefined;
  const released = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route(ROW_URL, async (route) => {
    sent += 1;
    await released;
    await route.continue();
  });
  return { count: () => sent, release };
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
  await failSaves(page);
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
  await expect(gap(page, "Typed and not saved")).toBeVisible();
  expect(await storedGaps(request)).toEqual([
    ["o2c", null, ["Typed and not saved"]],
  ]);
});

test("submitting saves what is typed first, or does not submit", async ({
  page,
  request,
}) => {
  await openO2c(page);
  await addGap(page, "Typed and not saved");
  const submit = page.getByRole("button", { name: "Submit for review" });
  const status = async () =>
    (await storedRows(request)).find((row) => row.streamType === "o2c")
      ?.approvalStatus;

  await failSaves(page);
  await submit.click();
  await expect(
    page.getByText(/^Your changes could not be saved, so nothing was submitted/),
  ).toBeVisible();
  await expect(gap(page, "Typed and not saved")).toBeVisible();
  expect(await status()).toBe("draft");
  await page.unroute(ROW_URL);

  // Saved, but not submitted: the banner says both.
  await page.route(STATUS_URL, (route) =>
    route.fulfill({ status: 500, json: { detail: "status down" } }),
  );
  await submit.click();
  await expect(
    page.getByText(/^Your changes were saved\. .*status down/),
  ).toBeVisible();
  expect(await storedGaps(request)).toEqual([
    ["o2c", null, ["Typed and not saved"]],
  ]);
  await page.unroute(STATUS_URL);

  await addGap(page, "Typed later");
  await submit.click();
  await expect(
    page.getByText(
      "Your changes were saved. Submitted for stakeholder review.",
    ),
  ).toBeVisible();
  await expect(gap(page, "Typed later")).toBeVisible();
  expect(await status()).toBe("in_review");
  expect(await storedGaps(request)).toEqual([
    ["o2c", null, ["Typed and not saved", "Typed later"]],
  ]);
});

test("resetting a rejected row saves what is typed first", async ({
  page,
  request,
}) => {
  const row = (await storedRows(request)).find(
    (item) => item.streamType === "o2c",
  );
  for (const approvalStatus of ["in_review", "rejected"]) {
    const set = await request.post(
      `${API}/api/v1/teleology/${engagementId}/rows/${row?.id}/status`,
      { headers, data: { approvalStatus } },
    );
    expect(set.status()).toBe(200);
  }
  await page.reload();
  await openO2c(page);
  await addGap(page, "Typed and not saved");
  await page.getByRole("button", { name: "Reset to draft" }).click();
  await expect(
    page.getByText("Your changes were saved. Row reset to draft."),
  ).toBeVisible();
  expect(await storedGaps(request)).toEqual([
    ["o2c", null, ["Typed and not saved"]],
  ]);
});

test("picking another stream saves what is typed first, or stays", async ({
  page,
  request,
}) => {
  const p2p = page.getByRole("button", { name: "P2P", exact: true });
  await openO2c(page);
  await addGap(page, "Typed on O2C");

  await failSaves(page);
  await p2p.click();
  await expect(
    page.getByText(/^Your changes could not be saved, so this row stays open/),
  ).toBeVisible();
  await expect(editorTitle(page, "Order to Cash")).toBeVisible();
  await expect(gap(page, "Typed on O2C")).toBeVisible();
  await page.unroute(ROW_URL);

  await p2p.click();
  await expect(editorTitle(page, "Procure to Pay")).toBeVisible();
  await expect(page.getByText("Your changes were saved.")).toBeVisible();
  await addGap(page, "Typed on P2P");
  await openO2c(page);
  await expect(gap(page, "Typed on O2C")).toBeVisible();
  const stored = await storedGaps(request);
  expect(stored).toHaveLength(2);
  expect(stored).toContainEqual(["o2c", null, ["Typed on O2C"]]);
  expect(stored).toContainEqual(["p2p", null, ["Typed on P2P"]]);

  // Nothing typed since, so moving on claims nothing.
  await p2p.click();
  await expect(editorTitle(page, "Procure to Pay")).toBeVisible();
  await expect(page.getByText("Your changes were saved.")).toBeHidden();
});

test("adding a row, then picking one, saves what is typed first", async ({
  page,
  request,
}) => {
  await openO2c(page);
  await addGap(page, "Typed on O2C");
  await page.getByRole("combobox").filter({ hasText: "Function" }).click();
  await pickOption(page, "Sales");
  const add = page.getByRole("button", { name: "Add row" });

  // An API that answers with no row must not leave the page disabled.
  await page.route(ROWS_URL, (route) =>
    route.fulfill({ status: 200, json: null }),
  );
  await add.click();
  await expect(
    page.getByText("Your changes were saved. Could not save."),
  ).toBeVisible();
  await expect(add).toBeEnabled();
  await page.unroute(ROWS_URL);

  await addGap(page, "Typed again");
  await add.click();
  await expect(
    page.getByText("Your changes were saved. Added Sales drill-down."),
  ).toBeVisible();
  await expect(editorTitle(page, "Sales")).toBeVisible();

  await addGap(page, "Typed on Sales");
  await page.getByRole("cell", { name: "O2C Order to Cash" }).click();
  await expect(editorTitle(page, "Order to Cash")).toBeVisible();
  const stored = await storedGaps(request);
  expect(stored).toHaveLength(2);
  expect(stored).toContainEqual([
    "o2c",
    null,
    ["Typed on O2C", "Typed again"],
  ]);
  expect(stored).toContainEqual(["o2c", "sales", ["Typed on Sales"]]);
});

test("the editor is locked while it is being saved", async ({ page }) => {
  await openO2c(page);
  await addGap(page, "Typed and not saved");
  let answer = (): void => undefined;
  const asked = new Promise<void>((resolve) => {
    answer = resolve;
  });
  await page.route(ROW_URL, async (route) => {
    await asked;
    await route.continue();
  });
  await page.getByRole("button", { name: "Save outcomes" }).click();
  await expect(page.getByPlaceholder("Add gap…")).toBeHidden();
  answer();
  await expect(page.getByText("Target outcomes saved.")).toBeVisible();
  await expect(page.getByPlaceholder("Add gap…")).toBeVisible();
  await expect(gap(page, "Typed and not saved")).toBeVisible();
});

test("a link out of the page saves what is typed first, or stays", async ({
  page,
  request,
}) => {
  await openO2c(page);
  await addGap(page, "Typed and not saved");
  // The address changes only once the next page is here; asking for it is
  // the first sign of leaving.
  let askedForNext = 0;
  page.on("request", (sent) => {
    if (
      NEXT_PAGE.test(new URL(sent.url()).pathname) &&
      !sent.headers()["next-router-prefetch"]
    ) {
      askedForNext += 1;
    }
  });

  await failSaves(page);
  // The end of the editor, where the top of the page is out of view.
  await page
    .getByRole("button", { name: "Submit for review" })
    .scrollIntoViewIfNeeded();
  await expect(draftButton(page)).not.toBeInViewport();
  await continueLink(page).click();
  await expect(
    page.getByText(
      "Your changes could not be saved, so this page stays open: disk full",
    ),
  ).toBeInViewport();
  await expect(gap(page, "Typed and not saved")).toBeVisible();
  expect(askedForNext).toBe(0);
  await page.unroute(ROW_URL);

  // The second click finds the save still running, and must not send another.
  const saves = await holdSaves(page);
  await continueLink(page).click();
  await expect(page.getByPlaceholder("Add gap…")).toBeHidden();
  await continueLink(page).click();
  expect(askedForNext).toBe(0);
  saves.release();
  await expect(page).toHaveURL(NEXT_PAGE);
  expect(askedForNext).toBeGreaterThan(0);
  expect(saves.count()).toBe(1);
  expect(await storedGaps(request)).toEqual([
    ["o2c", null, ["Typed and not saved"]],
  ]);
});

test("a link that does not leave the page saves nothing", async ({
  page,
  context,
  request,
}) => {
  await openO2c(page);
  await addGap(page, "Typed and not saved");
  const opened = context.waitForEvent("page");
  await continueLink(page).click({ modifiers: ["ControlOrMeta"] });
  await (await opened).close();
  await page.getByRole("link", { name: /^4\b.*Target State/ }).click();
  await expect(gap(page, "Typed and not saved")).toBeVisible();
  await expect(page.getByPlaceholder("Add gap…")).toBeVisible();
  expect(await storedGaps(request)).toEqual([]);
});

test("the browser's Back saves what is typed, once", async ({
  page,
  request,
}) => {
  const returnHere = async (): Promise<void> => {
    await page.getByRole("link", { name: "Back to Target State" }).click();
    await openO2c(page);
  };
  await continueLink(page).click();
  await expect(page).toHaveURL(NEXT_PAGE);
  await returnHere();
  await addGap(page, "Typed before Back");
  await page.goBack();
  await expect(page).toHaveURL(NEXT_PAGE);
  await expect
    .poll(() => storedGaps(request))
    .toEqual([["o2c", null, ["Typed before Back"]]]);

  // A save already running is not sent again.
  await returnHere();
  await addGap(page, "Typed later");
  const saves = await holdSaves(page);
  await page.getByRole("button", { name: "Save outcomes" }).click();
  await expect(page.getByPlaceholder("Add gap…")).toBeHidden();
  await page.goBack();
  await expect(page).toHaveURL(NEXT_PAGE);
  saves.release();
  await expect
    .poll(() => storedGaps(request))
    .toEqual([["o2c", null, ["Typed before Back", "Typed later"]]]);
  expect(saves.count()).toBe(1);
});

test("closing the tab asks, only while something is not saved", async ({
  page,
}) => {
  await openO2c(page);
  await addGap(page, "Typed and not saved");
  const asked = page.waitForEvent("dialog");
  await page.close({ runBeforeUnload: true });
  const dialog = await asked;
  expect(dialog.type()).toBe("beforeunload");
  await dialog.dismiss();
  await expect(gap(page, "Typed and not saved")).toBeVisible();

  await page.getByRole("button", { name: "Save outcomes" }).click();
  await expect(page.getByText("Target outcomes saved.")).toBeVisible();
  let askedAgain = false;
  page.on("dialog", (again) => {
    askedAgain = true;
    void again.accept();
  });
  const closed = page.waitForEvent("close");
  await page.close({ runBeforeUnload: true });
  await closed;
  expect(askedAgain).toBe(false);
});

test("the page answers where it was clicked", async ({ page }) => {
  const save = page.getByRole("button", { name: "Save outcomes" });
  const atTheButtons = async (message: string): Promise<void> => {
    await expect(page.getByText(message)).toBeInViewport({ ratio: 1 });
    await expect(save).toBeInViewport();
    await expect(draftButton(page)).not.toBeInViewport();
  };
  await openO2c(page);
  await addGap(page, "First");
  await save.click();
  await atTheButtons("Target outcomes saved.");

  await addGap(page, "Second");
  await failSaves(page);
  await save.click();
  await atTheButtons("disk full");
  await page.getByRole("button", { name: "Submit for review" }).click();
  await atTheButtons(
    "Your changes could not be saved, so nothing was submitted: disk full",
  );
  await page.unroute(ROW_URL);
  await page.getByRole("button", { name: "Submit for review" }).click();
  await atTheButtons(
    "Your changes were saved. Submitted for stakeholder review.",
  );

  // Clicked at the top, answered at the top.
  await addGap(page, "Third");
  await page.getByRole("button", { name: "P2P", exact: true }).click();
  await expect(page.getByText("Your changes were saved.")).toBeInViewport();
  await expect(draftButton(page)).toBeInViewport();
});
