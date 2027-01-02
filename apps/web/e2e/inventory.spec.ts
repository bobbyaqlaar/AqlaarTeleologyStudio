import { expect, test, type Page } from "@playwright/test";
import {
  addParticipant,
  createEngagement,
  deleteEngagement,
  demoIdentityHeaders,
} from "./lib/api";
import { pickOption } from "./lib/demo-recording-flow";
import { atTheBottom } from "./lib/scroll";
import { endpoint } from "../lib/config/endpoints";
import { NAME_LENGTH } from "../lib/inventory/inventory";
import { API_WRITE, BASELINE_LOAD, UI_SETTLE } from "../lib/testing/budgets";

/** PB-108: a client's applications and platforms, and the steps that run on them. */

const API = endpoint("profiles.e2e.api");
const consultant = demoIdentityHeaders("consultant");
const stakeholder = demoIdentityHeaders("stakeholder");
// data/baselines/telecom/o2c.bpmn: "Develop Sales Proposal"
const STEP = "Task_etom_EARoot_EA5_EA1_EA2_EA7571";

// A click on something that is not there would use up the whole test.
test.use({ actionTimeout: UI_SETTLE });

let engagementId: string;

test.beforeEach(async ({ request }) => {
  engagementId = await createEngagement(request, {
    apiBase: API,
    headers: consultant,
    name: `Applications ${Date.now()}`,
  });
});

test.afterEach(async ({ request }) => {
  await deleteEngagement(request, {
    apiBase: API,
    headers: consultant,
    engagementId,
  });
});

async function tagsOnStep(page: Page): Promise<string[]> {
  const process = await page.request.get(
    `${API}/api/v1/process/${engagementId}/o2c`,
    { headers: consultant },
  );
  const inventory = await page.request.get(
    `${API}/api/v1/inventory/${engagementId}`,
    { headers: consultant },
  );
  const { elementMeta } = (await process.json()) as {
    elementMeta: Record<string, { systems?: string[] }>;
  };
  const { applications } = (await inventory.json()) as {
    applications: { id: string; name: string }[];
  };
  const names = new Map(applications.map((item) => [item.id, item.name]));
  return (elementMeta[STEP]?.systems ?? []).map((id) => names.get(id) ?? id);
}

test("a consultant records an application and keeps what is known about it", async ({
  page,
  request,
}) => {
  await addParticipant(request, {
    apiBase: API,
    headers: consultant,
    engagementId,
    participant: {
      userId: stakeholder["X-OTS-User-Id"],
      displayName: stakeholder["X-OTS-User-Name"],
      role: "stakeholder",
      functionUnits: ["sales"],
    },
  });
  await page.goto(`/engagements/${engagementId}/settings`);
  await page.getByRole("link", { name: "Open applications" }).click();
  await expect(page.getByText("No applications yet")).toBeVisible();

  await page.getByRole("button", { name: "Add application" }).click();
  const add = page.getByRole("dialog", { name: "Add an application" });
  await add.getByLabel("Name").fill("Policy Admin");
  await add.getByRole("button", { name: "Add application" }).click();
  const row = page.getByRole("listitem").filter({ hasText: "Policy Admin" });
  await expect(row).toBeVisible({ timeout: API_WRITE });
  await expect(row).toContainText("Owner: not known");
  await expect(row).toContainText("Bought or built: not known");
  await expect(row).toContainText("In use since: not known");

  await row.getByRole("button", { name: "Edit Policy Admin" }).click();
  const edit = page.getByRole("dialog", { name: "Edit Policy Admin" });
  await edit.getByLabel("Function").click();
  await pickOption(page, "Finance");
  await edit.getByLabel("Contact").fill("Claims team");
  await edit.getByRole("radio", { name: "Built in-house" }).check();
  await edit.getByLabel("In use since").fill("2009-03-14");
  await edit.getByRole("checkbox", { name: /approximate/ }).check();
  await edit.getByRole("button", { name: "Save changes" }).click();
  await expect(row).toContainText("Owner: Finance · Claims team", {
    timeout: API_WRITE,
  });
  await expect(row).toContainText(
    /Built in-house · In use since about 2009 \(about \d+ years\)/,
  );

  // The same name twice is refused, where the person can see it: on a phone
  // the end of the dialog is off the screen when Enter is pressed at the top.
  await page.setViewportSize({ width: 375, height: 600 });
  await page.getByRole("button", { name: "Add application" }).click();
  await add.getByLabel("Name").fill("policy admin");
  await add.getByLabel("Name").press("Enter");
  await expect(
    add.getByText(/“Policy Admin” is already in the inventory/),
  ).toBeInViewport({ ratio: 1, timeout: API_WRITE });
  await page.setViewportSize({ width: 1280, height: 720 });
  await add.getByRole("button", { name: "Cancel" }).click();

  // A stakeholder reads the list and cannot change it.
  await page.getByRole("button", { name: "consultant", exact: true }).click();
  await page.getByRole("menuitemradio", { name: "stakeholder" }).click();
  await page.keyboard.press("Escape");
  // The window reads the list again when it gets the focus.
  const [read] = await Promise.all([
    page.waitForResponse((answer) => /\/inventory\/[^/]+$/.test(answer.url()), {
      timeout: UI_SETTLE,
    }),
    page.evaluate(() => window.dispatchEvent(new Event("focus"))),
  ]);
  expect(read.status()).toBe(200);
  await expect(page.getByText(/A consultant can change this list/)).toBeVisible();
  await expect(row).toBeVisible();
  await expect(page.getByRole("button", { name: /^(Add|Edit|Remove)/ })).toHaveCount(0);
});

test("a consultant says what an application runs on", async ({ page }) => {
  await page.goto(`/engagements/${engagementId}/settings`);
  await page.getByRole("link", { name: "Open applications" }).click();
  await page.getByRole("button", { name: "Add application" }).click();
  const add = page.getByRole("dialog", { name: "Add an application" });
  await expect(add.getByRole("group", { name: "Runs on" })).toContainText(
    "No platforms yet",
  );
  await add.getByLabel("Name").fill("Ledger");
  await add.getByRole("button", { name: "Add application" }).click();
  const ledger = page.getByRole("listitem").filter({ hasText: "Ledger" });
  await expect(ledger).toContainText("Platform not known", { timeout: API_WRITE });

  // The other list, with the same facts and words of its own.
  await page.getByRole("link", { name: "Platforms" }).click();
  await expect(page.getByText("No platforms yet")).toBeVisible({
    timeout: UI_SETTLE,
  });
  for (const name of ["z/OS", "AWS"]) {
    await page.getByRole("button", { name: "Add platform" }).click();
    const dialog = page.getByRole("dialog", { name: "Add a platform" });
    await dialog.getByLabel("Name").fill(name);
    await dialog.getByRole("radio", { name: "Bought" }).check();
    await expect(dialog.getByRole("group", { name: "Runs on" })).toHaveCount(0);
    await dialog.getByRole("button", { name: "Add platform" }).click();
    await expect(
      page.getByRole("status").filter({ hasText: `${name} was added.` }),
    ).toBeVisible({ timeout: API_WRITE });
  }
  const aws = page.getByRole("listitem").filter({ hasText: "AWS" });
  await expect(aws).toContainText("Bought · In use since: not known");
  await expect(aws).not.toContainText("Platform not known");

  await page.getByRole("link", { name: "Applications", exact: true }).click();
  await ledger.getByRole("button", { name: "Edit Ledger" }).click();
  const edit = page.getByRole("dialog", { name: "Edit Ledger" });
  await edit.getByRole("checkbox", { name: "z/OS" }).check();
  await edit.getByRole("checkbox", { name: "AWS" }).check();
  await edit.getByRole("button", { name: "Save changes" }).click();
  await expect(ledger).toContainText("Runs on: AWS, z/OS", { timeout: API_WRITE });

  // In use, so it stays, and the answer says by what.
  await page.goto(`/engagements/${engagementId}/platforms`);
  await page.getByRole("button", { name: "Remove AWS" }).click();
  const remove = page.getByRole("dialog", { name: "Remove AWS?" });
  await remove.getByRole("button", { name: "Remove platform" }).click();
  await expect(remove.getByRole("alert")).toContainText("Applications: “Ledger”", {
    timeout: API_WRITE,
  });
  await remove.getByRole("button", { name: "Cancel" }).click();

  // Unticked, it can go. What was ticked before shows as ticked.
  await page.goto(`/engagements/${engagementId}/applications`);
  await ledger.getByRole("button", { name: "Edit Ledger" }).click();
  await expect(edit.getByRole("checkbox", { name: "z/OS" })).toBeChecked();
  await edit.getByRole("checkbox", { name: "AWS" }).uncheck();
  await edit.getByRole("button", { name: "Save changes" }).click();
  await expect(ledger.getByText("Runs on: z/OS", { exact: true })).toBeVisible({
    timeout: API_WRITE,
  });
  await page.goto(`/engagements/${engagementId}/platforms`);
  await page.getByRole("button", { name: "Remove AWS" }).click();
  await remove.getByRole("button", { name: "Remove platform" }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "AWS was removed." }),
  ).toBeVisible({ timeout: API_WRITE });
  await expect(page.getByRole("listitem").filter({ hasText: "z/OS" })).toBeVisible();
});

test("a platform that is removed while it is ticked does not block the dialog", async ({
  page,
  request,
}) => {
  const base = `${API}/api/v1/inventory/${engagementId}`;
  const made: Record<string, { id: string }> = {};
  // The longest name the API takes, without a place to break it.
  for (const name of ["AWS", "z/OS", "x".repeat(NAME_LENGTH)]) {
    const answer = await request.post(`${base}/platforms`, {
      headers: consultant,
      data: { name },
    });
    expect(answer.status(), await answer.text()).toBe(200);
    made[name] = (await answer.json()) as { id: string };
  }
  await page.goto(`/engagements/${engagementId}/applications`);
  await page.getByRole("button", { name: "Add application" }).click();
  const add = page.getByRole("dialog", { name: "Add an application" });
  await add.getByLabel("Name").fill("Ledger");
  await add.getByRole("checkbox", { name: "AWS" }).check();
  const sideways = (dialog: Element): number =>
    dialog.scrollWidth - dialog.clientWidth;
  expect(await add.evaluate(sideways)).toBe(0);
  await add.getByRole("checkbox", { name: "z/OS" }).check();
  const gone = await request.delete(`${base}/platforms/${made.AWS.id}`, {
    headers: consultant,
  });
  expect(gone.status()).toBe(204);

  await add.getByRole("button", { name: "Add application" }).click();
  await expect(add.getByRole("alert")).toContainText(
    "A platform you chose is no longer in the inventory",
    { timeout: API_WRITE },
  );
  // It left the choices, so the next try is about the other one only.
  await expect(add.getByRole("checkbox", { name: "AWS" })).toHaveCount(0);
  await add.getByRole("button", { name: "Add application" }).click();
  await expect(
    page.getByRole("listitem").filter({ hasText: "Ledger" }),
  ).toContainText("Runs on: z/OS", { timeout: API_WRITE });
});

test("a step runs on the client's own applications, by name, on every screen", async ({
  page,
  request,
}) => {
  test.setTimeout(BASELINE_LOAD * 3);
  const post = async (path: string, data?: object): Promise<void> => {
    const answer = await request.post(`${API}/api/v1/${path}`, {
      headers: consultant,
      data,
      timeout: BASELINE_LOAD,
    });
    expect(answer.status(), await answer.text()).toBe(200);
  };
  await post(`engagements/${engagementId}/streams/o2c/load-baseline`);
  await post(`inventory/${engagementId}/applications`, { name: "Policy Admin" });

  await page.goto(`/engagements/${engagementId}/streams/o2c/process`);
  await page.getByRole("button", { name: "BPMN diagram" }).click();
  await page.locator(`.djs-element[data-element-id="${STEP}"]`).click();
  await page.locator("#function-unit").click();
  await pickOption(page, "Sales");
  const panel = page.getByRole("region", { name: "Applications" });
  await panel.getByRole("combobox").click();
  await pickOption(page, "Policy Admin");
  await expect(
    panel.getByRole("button", { name: "Remove Policy Admin" }),
  ).toBeVisible({ timeout: API_WRITE });

  // A name that is taken is refused, and the reason is on the screen.
  const taken = /“Policy Admin” is already in the inventory/;
  const addButton = page.getByRole("button", { name: "Add", exact: true });
  await panel.getByRole("combobox").click();
  await pickOption(page, "Another application…");
  await panel.getByLabel("Name of the application").fill("policy admin");
  await atTheBottom(addButton);
  await addButton.click();
  await expect(panel.getByText(taken)).toBeInViewport({
    ratio: 1,
    timeout: API_WRITE,
  });

  // One that is not in any list, typed at the step.
  await panel.getByLabel("Name of the application").fill("Rating Engine");
  await addButton.click();
  await expect(
    panel.getByRole("button", { name: "Remove Rating Engine" }),
  ).toBeVisible({ timeout: API_WRITE });

  // The workshop changes the main one. The other one stays.
  await page.goto(`/engagements/${engagementId}/workshop`);
  await page.getByRole("checkbox", { name: "Sales" }).check();
  await page.getByRole("button", { name: "Start session" }).click();
  const main = page.getByRole("combobox", { name: "Main application" });
  await page
    .getByRole("complementary")
    .getByRole("button", { name: "Develop Sales Proposal" })
    .click();
  await expect(main).toContainText("Policy Admin");
  await main.click();
  await pickOption(page, /^Salesforce/);
  await expect(main).toContainText("Salesforce", { timeout: API_WRITE });
  await expect(page.getByText("Rating Engine")).toBeVisible();
  expect(await tagsOnStep(page)).toEqual(["Salesforce", "Rating Engine"]);
  // So does one typed here, and its name is on screen at once.
  await main.click();
  await pickOption(page, "Another application…");
  await page.getByLabel("Name of the application").fill("Quote Desk");
  await addButton.click();
  await expect(main).toContainText("Quote Desk", { timeout: API_WRITE });
  expect(await tagsOnStep(page)).toEqual(["Quote Desk", "Rating Engine"]);

  // In use, so it stays, and the answer says where.
  await page.goto(`/engagements/${engagementId}/applications`);
  await page.getByRole("button", { name: "Remove Rating Engine" }).click();
  const remove = page.getByRole("dialog", { name: "Remove Rating Engine?" });
  await remove.getByRole("button", { name: "Remove application" }).click();
  await expect(remove.getByRole("alert")).toContainText(
    "Order to Cash: “Develop Sales Proposal”",
    { timeout: API_WRITE },
  );
  await remove.getByRole("button", { name: "Cancel" }).click();

  // Nothing names this one any more.
  await page.getByRole("button", { name: "Remove Policy Admin" }).click();
  await page.getByRole("button", { name: "Remove application" }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "Policy Admin was removed." }),
  ).toBeVisible({ timeout: API_WRITE });

  // A new name shows wherever the step does.
  await page.getByRole("button", { name: "Edit Rating Engine" }).click();
  const edit = page.getByRole("dialog", { name: "Edit Rating Engine" });
  await edit.getByLabel("Name").fill("Pricing Core");
  await edit.getByRole("button", { name: "Save changes" }).click();
  await expect(
    page.getByRole("listitem").filter({ hasText: "Pricing Core" }),
  ).toBeVisible({ timeout: API_WRITE });
  await page.goto(`/engagements/${engagementId}/reality`);
  await expect(page.getByText("Quote Desk, Pricing Core").first()).toBeVisible();
});
