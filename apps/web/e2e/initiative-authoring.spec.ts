import {
  expect,
  test,
  type APIRequestContext,
  type Locator,
  type Page,
} from "@playwright/test";
import {
  createEngagement,
  deleteEngagement,
  demoIdentityHeaders,
} from "./lib/api";
import { pickOption } from "./lib/demo-recording-flow";
import { atTheBottom } from "./lib/scroll";
import { endpoint } from "../lib/config/endpoints";
import { API_WRITE, MODEL_STEP } from "../lib/testing/budgets";
import type { Engagement, Initiative, Inventory } from "../lib/types";

/**
 * PB-110: a consultant writes an initiative by hand and edits a draft one, and
 * no action on the page loses what is typed. On the stub model.
 */

const API = endpoint("profiles.e2e.api");
const headers = demoIdentityHeaders("consultant");
const LIST_URL = "**/api/v1/solutions/*/initiatives";
const ROW_URL = "**/api/v1/solutions/*/initiatives/*";
const GAP_PAGE = /\/alignment$/;

let engagementId: string;

test.beforeEach(async ({ request }) => {
  engagementId = await createEngagement(request, {
    apiBase: API,
    headers,
    name: `Initiatives ${Date.now()}`,
  });
});

test.afterEach(async ({ request }) => {
  await deleteEngagement(request, { apiBase: API, headers, engagementId });
});

const button = (page: Page, name: string) =>
  page.getByRole("button", { name, exact: true });
const newForm = (page: Page) =>
  page.getByRole("form", { name: "New initiative" });
const editForm = (page: Page) =>
  page.getByRole("form", { name: "Edit initiative" });
const nameField = (page: Page) => page.getByLabel("Name", { exact: true });
const summary = (page: Page) => page.getByLabel("Summary", { exact: true });

const listUrl = () => `${API}/api/v1/solutions/${engagementId}/initiatives`;

/** What is stored, not only what is on the screen. */
async function stored(request: APIRequestContext): Promise<Initiative[]> {
  const reply = await request.get(listUrl(), { headers });
  expect(reply.status()).toBe(200);
  return (await reply.json()) as Initiative[];
}

async function seed(
  request: APIRequestContext,
  name: string,
  streams = ["o2c"],
): Promise<Initiative> {
  const reply = await request.post(listUrl(), {
    headers,
    data: { name, narrative: "As agreed.", streams },
  });
  expect(reply.status()).toBe(200);
  return (await reply.json()) as Initiative;
}

async function open(page: Page): Promise<void> {
  await page.goto(`/engagements/${engagementId}/initiatives`);
  await expect(button(page, "New initiative")).toBeVisible();
}

test("a consultant writes an initiative by hand", async ({ page, request }) => {
  await open(page);
  await button(page, "New initiative").click();
  await expect(nameField(page)).toBeFocused();
  // Nothing typed at all is not a save that worked.
  await button(page, "Save initiative").click();
  await expect(
    newForm(page).getByText("An initiative needs a name."),
  ).toBeVisible();
  await summary(page).fill("Typed before the name");
  await button(page, "Save initiative").click();
  await expect(
    newForm(page).getByText("An initiative needs a name."),
  ).toBeInViewport({ ratio: 1 });
  await expect(summary(page)).toHaveValue("Typed before the name");
  expect(await stored(request)).toEqual([]);

  await nameField(page).fill("One claims desk");
  await page.getByLabel("Now", { exact: true }).check();
  await page.getByLabel("Cost", { exact: true }).fill("Less rework");
  await page
    .getByLabel("Gaps it covers, one per line")
    .fill("Two intakes\nLate invoices");
  await page.getByLabel("Sales", { exact: true }).check();
  await button(page, "Save initiative").click();
  await expect(page.getByText("Saved “One claims desk”.")).toBeInViewport({
    ratio: 1,
  });
  await expect(newForm(page)).toBeHidden();
  await expect(page.getByText("Written by hand")).toBeVisible();
  await expect(
    page.getByText("How this initiative connects 1 process", { exact: true }),
  ).toBeVisible();

  const [item, ...others] = await stored(request);
  expect(others).toEqual([]);
  expect(item).toMatchObject({
    name: "One claims desk",
    narrative: "Typed before the name",
    horizon: "now",
    streams: ["o2c"],
    functionUnits: ["sales"],
    consolidates: ["Two intakes", "Late invoices"],
    orgImpact: { cost: "Less rework" },
    status: "draft",
    source: "manual",
  });
});

test("an initiative says which applications it replaces and changes", async ({
  page,
  request,
}) => {
  const inventory = async (): Promise<string[]> => {
    const reply = await request.get(`${API}/api/v1/inventory/${engagementId}`, {
      headers,
    });
    expect(reply.status()).toBe(200);
    const { applications } = (await reply.json()) as Inventory;
    return applications.map((item) => item.name);
  };
  const picker = page.getByRole("combobox", { name: "Add application…" });
  const typed = page.getByLabel("Name of the application");
  const part = (name: string) =>
    newForm(page).getByRole("group", { name, exact: true });

  await open(page);
  await button(page, "New initiative").click();
  await nameField(page).fill("One claims desk");
  await picker.click();
  await pickOption(page, /^Salesforce/);
  await expect(part("Salesforce")).toBeVisible();
  // A suggestion joins the client's list with the save, not before it.
  expect(await inventory()).toEqual([]);

  // One that is in no list. Enter adds it, and does not save the initiative.
  await picker.click();
  await pickOption(page, "Another application…");
  await typed.fill("Claims Ledger");
  await button(page, "Save initiative").click();
  await expect(typed).toBeVisible();
  expect(
    await typed.evaluate((input: HTMLInputElement) => input.validationMessage),
  ).toBe("Choose Add or Cancel first.");
  await typed.press("Enter");
  await expect(part("Claims Ledger")).toBeVisible({ timeout: API_WRITE });
  // The next thing to answer, for someone who uses the keys.
  await expect(
    part("Claims Ledger").getByLabel("Replaces", { exact: true }),
  ).toBeFocused();
  await expect(nameField(page)).toHaveValue("One claims desk");
  expect(await inventory()).toEqual(["Claims Ledger"]);

  // A name that is taken is refused beside the field, and nothing is lost.
  await picker.click();
  await pickOption(page, "Another application…");
  await typed.fill("claims ledger");
  await atTheBottom(button(page, "Add"));
  await button(page, "Add").click();
  await expect(
    newForm(page).getByText(/“Claims Ledger” is already in the inventory/),
  ).toBeInViewport({ ratio: 1, timeout: API_WRITE });
  await expect(typed).toHaveValue("claims ledger");
  await button(page, "Cancel").click();

  // Neither effect is assumed.
  await part("Salesforce").getByLabel("Replaces", { exact: true }).check();
  await button(page, "Save initiative").click();
  await expect(
    newForm(page).getByText(
      "Say whether it replaces or changes each application.",
    ),
  ).toBeInViewport({ ratio: 1 });
  expect(await stored(request)).toEqual([]);
  await part("Claims Ledger").getByLabel("Changes", { exact: true }).check();
  await part("Claims Ledger")
    .getByLabel("What changes (optional)")
    .fill("Payment runs");
  await button(page, "Save initiative").click();
  await expect(page.getByText("Saved “One claims desk”.")).toBeVisible({
    timeout: API_WRITE,
  });
  await expect(page.getByText("Replaces: Salesforce")).toBeVisible();
  await expect(page.getByText("Changes: Claims Ledger")).toBeVisible();
  await expect(page.getByRole("list", { name: "Changes" })).toHaveText(
    "Claims Ledger: Payment runs",
  );
  const [item] = await stored(request);
  expect(
    item.applications.map(({ name, effect, note }) => [name, effect, note]),
  ).toEqual([
    ["Salesforce", "replaces", ""],
    ["Claims Ledger", "changes", "Payment runs"],
  ]);
  expect(await inventory()).toEqual(["Claims Ledger", "Salesforce"]);

  // While the initiative names it, it stays; once taken off, it can go.
  await button(page, "Accept").click();
  await expect(page.getByText("Accepted “One claims desk”.")).toBeVisible();
  const remove = async (name: string) => {
    await page.goto(`/engagements/${engagementId}/applications`);
    await button(page, `Remove ${name}`).click();
    await button(page, "Remove application").click();
  };
  await remove("Salesforce");
  await expect(page.getByRole("dialog").getByRole("alert")).toContainText(
    "Initiatives: “One claims desk” (accepted). Take it off these initiatives " +
      "first. An accepted or dismissed initiative must go back to draft first.",
    { timeout: API_WRITE },
  );
  await open(page);
  await button(page, "Return to draft").click();
  await button(page, "Edit One claims desk").click();
  await button(page, "Remove Salesforce").click();
  await button(page, "Save initiative").click();
  await expect(page.getByText("Saved “One claims desk”.")).toBeVisible({
    timeout: API_WRITE,
  });
  await expect(page.getByText("Replaces: Salesforce")).toBeHidden();
  await remove("Salesforce");
  await expect(page.getByText("Salesforce was removed.")).toBeVisible({
    timeout: API_WRITE,
  });
});

test("the form still names an application when the list cannot be read", async ({
  page,
  request,
}) => {
  const added = await request.post(
    `${API}/api/v1/inventory/${engagementId}/applications`,
    { headers, data: { name: "Claims Ledger" } },
  );
  const { id } = (await added.json()) as { id: string };
  const named = { applicationId: id, effect: "changes" };
  const made = await request.post(listUrl(), {
    headers,
    data: { name: "Shared record", streams: ["o2c"], applications: [named] },
  });
  expect(made.status()).toBe(200);
  await page.route(`**/api/v1/inventory/${engagementId}`, (route) =>
    route.fulfill({ status: 503, json: { detail: "down" } }),
  );
  await open(page);
  await button(page, "Edit Shared record").click();
  const ledger = editForm(page).getByRole("group", { name: "Claims Ledger" });
  await expect(ledger).toBeVisible();
  await expect(
    editForm(page).getByText(/The list of applications is unavailable/),
  ).toBeVisible();
  // What is there can still be changed.
  await ledger.getByLabel("Replaces", { exact: true }).check();
  await button(page, "Save initiative").click();
  await expect(page.getByText("Replaces: Claims Ledger")).toBeVisible({
    timeout: API_WRITE,
  });
});

test("an application that was removed meanwhile is refused, and can be taken off", async ({
  page,
  request,
}) => {
  const list = `${API}/api/v1/inventory/${engagementId}/applications`;
  const added = await request.post(list, {
    headers,
    data: { name: "Claims Ledger" },
  });
  const { id } = (await added.json()) as { id: string };
  await open(page);
  await button(page, "New initiative").click();
  await nameField(page).fill("One claims desk");
  await page.getByRole("combobox", { name: "Add application…" }).click();
  await pickOption(page, "Claims Ledger");
  await newForm(page).getByLabel("Replaces", { exact: true }).check();
  expect((await request.delete(`${list}/${id}`, { headers })).status()).toBe(204);
  await button(page, "Save initiative").click();
  await expect(
    newForm(page).getByText(
      "An application you chose is no longer in the inventory. Choose another one.",
    ),
  ).toBeInViewport({ ratio: 1, timeout: API_WRITE });
  await expect(nameField(page)).toHaveValue("One claims desk");
  const gone = button(page, "Remove Removed application");
  await expect(gone).toBeVisible();
  await gone.click();
  await expect(
    page.getByRole("group", { name: "Applications it replaces or changes" }),
  ).toBeFocused();
  await button(page, "Save initiative").click();
  await expect(page.getByText("Saved “One claims desk”.")).toBeVisible({
    timeout: API_WRITE,
  });
  expect((await stored(request))[0].applications).toEqual([]);
});

test("a long name stays inside the card and the form", async ({
  page,
  request,
}) => {
  // One word, as long as the API takes: it has nowhere to break by itself.
  const name = "Policyadministration".repeat(6);
  const added = await request.post(
    `${API}/api/v1/inventory/${engagementId}/applications`,
    { headers, data: { name } },
  );
  const { id } = (await added.json()) as { id: string };
  const made = await request.post(listUrl(), {
    headers,
    data: {
      name: "Shared record",
      streams: ["o2c"],
      applications: [{ applicationId: id, effect: "replaces" }],
    },
  });
  expect(made.status()).toBe(200);
  const right = async (shown: Locator): Promise<number> => {
    const box = await shown.boundingBox();
    return (box?.x ?? Infinity) + (box?.width ?? 0);
  };
  await open(page);
  const detail = page.getByRole("list", { name: "Replaces" });
  for (const width of [375, 1280]) {
    await page.setViewportSize({ width, height: 800 });
    expect(await right(page.getByText(`Replaces: ${name}`))).toBeLessThan(width);
    expect(await right(detail)).toBeLessThan(width);
  }
  // Beside the detail, the form keeps to its own column.
  await button(page, "Edit Shared record").click();
  const form = editForm(page);
  await expect(form).toBeVisible();
  const edge = await right(form);
  for (const inside of [
    form.getByRole("group", { name, exact: true }),
    page.getByRole("combobox", { name: "Add application…" }),
  ]) {
    await expect(inside).toBeVisible();
    expect(await right(inside)).toBeLessThan(edge);
  }
  await page.setViewportSize({ width: 375, height: 800 });
  expect(await right(form)).toBeLessThan(375);
});

test("a saved initiative is shown, also when it left the picked process", async ({
  page,
  request,
}) => {
  await seed(request, "Moves away");
  // Enough cards above it that its new place is off the screen.
  for (const name of ["A one", "A two", "A three", "A four", "A five"]) {
    await seed(request, name, ["p2p"]);
  }
  await open(page);
  await button(page, "Edit Moves away").click();
  await page.getByLabel("Order to Cash", { exact: true }).uncheck();
  await page.getByLabel("Procure to Pay", { exact: true }).check();
  await button(page, "Save initiative").click();
  await expect(page.getByText("Saved “Moves away”.")).toBeInViewport({
    ratio: 1,
  });
  const moved = (await stored(request)).find((i) => i.name === "Moves away");
  expect(moved?.streams).toEqual(["p2p"]);
});

test("only a draft can be edited", async ({ page, request }) => {
  await seed(request, "Shared record");
  await open(page);
  await button(page, "Accept").click();
  await expect(page.getByText("Accepted “Shared record”.")).toBeVisible();
  await expect(button(page, "Edit Shared record")).toBeHidden();
  await button(page, "Return to draft").click();
  await button(page, "Edit Shared record").click();
  await expect(editForm(page)).toBeVisible();
  await expect(button(page, "Discard changes")).toBeHidden();
  await summary(page).fill("Never saved");
  await button(page, "Discard changes").click();
  await expect(editForm(page)).toBeHidden();
  await expect(page.getByText("As agreed.")).toBeVisible();
  expect((await stored(request))[0].narrative).toBe("As agreed.");
});

test("an AI draft saves what is typed first, and keeps it", async ({
  page,
  request,
}) => {
  await open(page);
  let drafts = 0;
  page.on("request", (sent) => {
    drafts +=
      sent.method() === "POST" && sent.url().endsWith("/draft-initiatives")
        ? 1
        : 0;
  });
  const draft = button(page, "Draft initiatives with AI");
  const drafted = page.getByText(/AI drafted \d+ initiative/);
  await draft.click();
  await expect(drafted).toBeVisible({ timeout: MODEL_STEP });
  const before = await stored(request);
  const target = before.find((item) => item.streams.includes("o2c"));
  expect(target).toBeDefined();

  await button(page, `Edit ${target!.name}`).click();
  await summary(page).fill("Corrected in the room");
  await page.route(ROW_URL, (route) =>
    route.fulfill({ status: 500, json: { detail: "disk full" } }),
  );
  await draft.click();
  await expect(
    page.getByText(
      "Your changes could not be saved, so nothing was drafted: disk full",
    ),
  ).toBeInViewport();
  await expect(summary(page)).toHaveValue("Corrected in the room");
  expect(drafts).toBe(1);
  await page.unroute(ROW_URL);

  await draft.click();
  await expect(
    page.getByText(/^Your changes were saved\. AI drafted/),
  ).toBeVisible({ timeout: MODEL_STEP });
  expect(drafts).toBe(2);
  await expect(page.getByText("Corrected in the room")).toBeVisible();
  await expect(page.getByText(/, edited$/)).toBeVisible();
  const after = await stored(request);
  expect(after.find((item) => item.id === target!.id)?.narrative).toBe(
    "Corrected in the room",
  );
  // The rest were replaced, and the edited one was not drafted a second time.
  const kept = after.filter((item) => before.some((old) => old.id === item.id));
  expect(kept.map((item) => item.id)).toEqual([target!.id]);
  expect(after.filter((item) => item.name === target!.name)).toHaveLength(1);
});

test("a stale save is refused, keeps the text, and can be let go", async ({
  page,
  request,
}) => {
  const item = await seed(request, "Shared record");
  await open(page);
  await button(page, "Edit Shared record").click();
  await summary(page).fill("Typed on the old version");
  const other = await request.patch(`${listUrl()}/${item.id}`, {
    headers,
    data: { expectedUpdatedAt: item.updatedAt, narrative: "Saved by another" },
  });
  expect(other.status()).toBe(200);
  await button(page, "Save initiative").click();
  await expect(
    editForm(page).getByText(/This initiative changed since you opened it/),
  ).toBeInViewport({ ratio: 1 });
  await expect(summary(page)).toHaveValue("Typed on the old version");
  expect((await stored(request))[0].narrative).toBe("Saved by another");
  await button(page, "Discard changes").click();
  await expect(page.getByText("Saved by another")).toBeVisible();
});

test("another process, another form or a link saves what is typed first", async ({
  page,
  request,
}) => {
  await seed(request, "Shared record");
  await open(page);
  const narrative = async () => (await stored(request))[0].narrative;
  const saved = page.getByText("Your changes were saved.");

  await button(page, "Edit Shared record").click();
  await summary(page).fill("Before another process");
  await button(page, "P2P").click();
  await expect(saved).toBeVisible();
  await expect(page.getByText(/No initiatives touch/)).toBeVisible();
  expect(await narrative()).toBe("Before another process");

  await button(page, "O2C").click();
  await button(page, "Edit Shared record").click();
  await summary(page).fill("Before another form");
  await button(page, "New initiative").click();
  await expect(newForm(page)).toBeVisible();
  await expect(saved).toBeVisible();
  expect(await narrative()).toBe("Before another form");

  // The new form has no name yet: every way out is refused, and says why.
  await summary(page).fill("No name yet");
  for (const [act, undone] of [
    [button(page, "P2P"), "the process was not changed"],
    [button(page, "Edit Shared record"), "nothing else was opened"],
    [
      page.getByRole("link", { name: "Back to Gap Analysis" }),
      "this page stays open",
    ],
  ] as const) {
    await act.click();
    await expect(
      page.getByText(
        `Your changes could not be saved, so ${undone}: An initiative needs a name.`,
      ),
    ).toBeInViewport();
    await expect(summary(page)).toHaveValue("No name yet");
  }

  await nameField(page).fill("Named at last");
  await page.getByRole("link", { name: "Back to Gap Analysis" }).click();
  await expect(page).toHaveURL(GAP_PAGE);
  expect((await stored(request)).map((item) => item.name).sort()).toEqual([
    "Named at last",
    "Shared record",
  ]);
});

test("the form is locked while it is being saved, and sent once", async ({
  page,
  request,
}) => {
  await open(page);
  let release = (): void => undefined;
  const released = new Promise<void>((resolve) => {
    release = resolve;
  });
  let sent = 0;
  await page.route(LIST_URL, async (route) => {
    if (route.request().method() === "POST") {
      sent += 1;
      await released;
    }
    await route.continue();
  });
  await button(page, "New initiative").click();
  await nameField(page).fill("Once");
  await nameField(page).press("Enter");
  await expect(nameField(page)).toBeDisabled();
  await expect(button(page, "Save initiative")).toBeDisabled();
  await expect(button(page, "Draft initiatives with AI")).toBeDisabled();
  await button(page, "P2P").click();
  await expect(newForm(page)).toBeVisible();
  release();
  await expect(page.getByText("Saved “Once”.")).toBeVisible();
  expect(sent).toBe(1);
  expect(await stored(request)).toHaveLength(1);
});

test("one loaded process is enough to write one by hand", async ({
  page,
  request,
}) => {
  const url = `${API}/api/v1/engagements/${engagementId}`;
  const engagement = (await (
    await request.get(url, { headers })
  ).json()) as Engagement;
  const config = await request.patch(`${url}/config`, {
    headers,
    data: {
      industry: engagement.industry,
      enterpriseFunctions: engagement.enterpriseFunctions,
      valueStreams: (engagement.valueStreamConfig ?? []).map((item) => ({
        ...item,
        enabled: item.type === "o2c",
      })),
      autoLoadTemplates: true,
    },
  });
  expect(config.status(), await config.text()).toBe(200);
  await open(page);
  await expect(
    page.getByText(
      "Drafting with AI needs at least two loaded processes. You can write an initiative for one process by hand.",
    ),
  ).toBeVisible();
  await expect(button(page, "Draft initiatives with AI")).toBeDisabled();
  await button(page, "New initiative").click();
  await nameField(page).fill("Just this one");
  await button(page, "Save initiative").click();
  await expect(page.getByText("Saved “Just this one”.")).toBeVisible();
  expect(await stored(request)).toHaveLength(1);
});
