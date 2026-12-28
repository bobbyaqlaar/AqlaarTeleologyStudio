import {
  expect,
  test,
  type APIRequestContext,
  type Locator,
  type Page,
} from "@playwright/test";
import {
  addParticipant,
  createEngagement,
  deleteEngagement,
  demoIdentityHeaders,
  type ParticipantInput,
} from "./lib/api";
import { endpoint } from "../lib/config/endpoints";
import { API_WRITE, UI_SETTLE } from "../lib/testing/budgets";
import type { UserRole } from "../lib/types";

/** PB-139: a consultant puts people on an engagement, on screen. */

const API = endpoint("profiles.e2e.api");
const consultant = demoIdentityHeaders("consultant");
const stakeholder = demoIdentityHeaders("stakeholder");

let engagementId: string;
let engagementName: string;

/** A Target State row waiting for review, owned by one function. */
async function rowInReview(
  request: APIRequestContext,
  functionUnit: string,
): Promise<string> {
  const url = `${API}/api/v1/teleology/${engagementId}/rows`;
  const created = await request.post(url, {
    headers: consultant,
    data: {
      streamType: "o2c",
      functionUnit,
      goals: [`Goal for ${functionUnit}`],
      gaps: [],
      ambitions: [],
    },
  });
  expect(created.status()).toBe(200);
  const { id } = (await created.json()) as { id: string };
  const submitted = await request.post(`${url}/${id}/status`, {
    headers: consultant,
    data: { approvalStatus: "in_review" },
  });
  expect(submitted.status()).toBe(200);
  return id;
}

async function switchRole(page: Page, from: UserRole, to: UserRole): Promise<void> {
  await page.getByRole("button", { name: from, exact: true }).click();
  await page.getByRole("menuitemradio", { name: to }).click();
  await page.keyboard.press("Escape");
  await expect(page.locator("[data-base-ui-inert]")).toHaveCount(0);
}

function reviewRow(page: Page, functionLabel: string): Locator {
  return page.locator("tbody tr").filter({ hasText: functionLabel });
}

test.beforeEach(async ({ request }) => {
  engagementName = `People ${Date.now()}`;
  engagementId = await createEngagement(request, {
    apiBase: API,
    headers: consultant,
    name: engagementName,
  });
});

test.afterEach(async ({ request }) => {
  await deleteEngagement(request, {
    apiBase: API,
    headers: consultant,
    engagementId,
  });
});

test("a consultant adds a stakeholder, who approves in scope and is refused outside it", async ({
  page,
  request,
}) => {
  await rowInReview(request, "sales");
  const operationsRow = await rowInReview(request, "operations");
  const submitted = await request.patch(
    `${API}/api/v1/engagements/${engagementId}/streams/o2c/approval`,
    { headers: consultant, data: { approvalStatus: "in_review" } },
  );
  expect(submitted.status()).toBe(200);

  // Before: Approve is offered, and refused.
  await page.goto(`/engagements/${engagementId}/review`);
  await expect(page.locator("tbody tr")).toHaveCount(3);
  await switchRole(page, "consultant", "stakeholder");
  await reviewRow(page, "Order to Cash")
    .getByRole("button", { name: "Approve" })
    .click();
  await expect(page.getByText("Engagement not found")).toBeVisible({
    timeout: API_WRITE,
  });

  // The stakeholder's own list is where the API meets them.
  await page.getByRole("link", { name: "Ontology-Teleology Studio" }).click();
  await expect(page).toHaveURL(/\/engagements$/);
  await expect(page.getByText(/^\d+ engagements?$/)).toBeVisible();
  await switchRole(page, "stakeholder", "consultant");

  await page.goto(`/engagements/${engagementId}/settings`);
  await page.getByRole("link", { name: "Open people" }).click();
  await expect(page).toHaveURL(/\/people$/);
  await page.getByRole("button", { name: "Add person" }).click();
  const dialog = page.getByRole("dialog", { name: "Add a person" });
  await dialog.getByRole("radio", { name: /^Stakeholder .*last seen/ }).check();
  await dialog.getByRole("checkbox", { name: "Sales" }).check();
  await dialog.getByRole("button", { name: "Add to engagement" }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "Stakeholder was added." }),
  ).toBeVisible({ timeout: API_WRITE });

  await page.goto(`/engagements/${engagementId}/review`);
  await expect(page.locator("tbody tr")).toHaveCount(3);
  await switchRole(page, "consultant", "stakeholder");
  const sales = reviewRow(page, "Sales");
  await sales.getByRole("button", { name: "Approve" }).click();
  await expect(sales.getByText("approved", { exact: true })).toBeVisible({
    timeout: UI_SETTLE,
  });
  await expect(
    reviewRow(page, "Operations").getByRole("button", { name: "Approve" }),
  ).toHaveCount(0);
  const outside = await request.post(
    `${API}/api/v1/teleology/${engagementId}/rows/${operationsRow}/status`,
    { headers: stakeholder, data: { approvalStatus: "approved" } },
  );
  expect(outside.status()).toBe(403);
});

const sam: ParticipantInput = {
  userId: stakeholder["X-OTS-User-Id"],
  displayName: "Stakeholder",
  role: "stakeholder",
  functionUnits: ["sales"],
};
const carla: ParticipantInput = {
  userId: "user-consultant-1",
  displayName: "Alex Morgan",
  role: "consultant",
  functionUnits: [],
};
const asCarla = {
  "X-OTS-User-Id": carla.userId,
  "X-OTS-User-Name": carla.displayName,
  "X-OTS-User-Role": carla.role,
};

const put = (
  request: APIRequestContext,
  participant: ParticipantInput,
  was?: ParticipantInput,
  headers = consultant,
): Promise<void> =>
  addParticipant(request, {
    apiBase: API,
    headers,
    engagementId,
    participant,
    was,
  });

const participantUrl = (userId: string): string =>
  `${API}/api/v1/engagements/${engagementId}/participants/${userId}`;

async function stored(
  request: APIRequestContext,
  headers = consultant,
): Promise<string[]> {
  const reply = await request.get(
    `${API}/api/v1/engagements/${engagementId}`,
    { headers },
  );
  expect(reply.status()).toBe(200);
  const body = (await reply.json()) as { participants: ParticipantInput[] };
  return body.participants.map(
    (person) =>
      `${person.displayName}|${person.role}|${(person.functionUnits ?? []).join()}`,
  );
}

async function openPeople(page: Page): Promise<void> {
  await page.goto(`/engagements/${engagementId}/people`);
  await expect(page.getByRole("heading", { name: "People", level: 1 })).toBeVisible();
}

/** The list answers with this engagement or nothing, as the API would for the
 * person asking. The real list takes 8 s and more here (PB-162). */
async function listOnlyThis(page: Page): Promise<void> {
  await page.route(`${API}/api/v1/engagements`, async (route) => {
    const reply = await route.fetch({
      url: `${API}/api/v1/engagements/${engagementId}`,
    });
    const found = reply.status() === 200 ? [await reply.json()] : [];
    await route.fulfill({ response: reply, status: 200, json: found });
  });
}

const list = (page: Page): Locator =>
  page.getByRole("list", { name: "People on this engagement" });
const banner = (page: Page, text: string): Locator =>
  page.locator('[data-slot="status-banner"]').filter({ hasText: text });
const button = (scope: Page | Locator, name: string): Locator =>
  scope.getByRole("button", { name, exact: true });

test("the picker says it holds only people who signed in within 12 months", async ({
  page,
}) => {
  const person = {
    userId: sam.userId,
    name: "Sam Hill",
    username: null,
    role: sam.role,
    lastSeenAt: new Date().toISOString(),
  };
  await page.route(`${API}/api/v1/engagements/*/people?*`, async (route) => {
    const search = new URL(route.request().url()).searchParams.get("search");
    const people = search === "sam" ? [person] : [];
    await route.fulfill({ json: { people, total: people.length } });
  });
  await openPeople(page);
  await button(page, "Add person").click();
  const dialog = page.getByRole("dialog", { name: "Add a person" });
  const said = dialog.getByRole("status");
  const remedy = "sign in and open the engagement list once";
  await expect(said).toContainText(
    "Nobody else has signed in within the last 12 months.",
  );
  await expect(said).toContainText(remedy);
  await dialog.getByLabel("Find a person").fill("sam");
  await expect(said).toHaveText(
    "Showing 1 of 1 who signed in within the last 12 months and are not on this engagement.",
  );
  await dialog.getByLabel("Find a person").fill("nobody");
  await expect(said).toContainText(
    "Nobody who signed in within the last 12 months matches that",
  );
  await expect(said).toContainText(remedy);
});

test("removing asks first, says what stays, and moves focus to the result", async ({
  page,
  request,
}) => {
  await put(request, sam);
  await openPeople(page);
  await button(page, "Remove Stakeholder").focus();
  await page.keyboard.press("Enter");
  const dialog = page.getByRole("dialog", { name: "Remove Stakeholder?" });
  await expect(dialog).toContainText("They lose access at once.");
  await expect(dialog).toContainText(
    "Their comments, approvals and audit entries stay",
  );
  // Cancelled: nothing happens, and the keyboard is where it was.
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await expect(button(page, "Remove Stakeholder")).toBeFocused();
  expect(await stored(request)).toHaveLength(2);

  await page.keyboard.press("Enter");
  await button(dialog, "Remove person").focus();
  await page.keyboard.press("Enter");
  const removed = banner(page, "Stakeholder was removed.");
  await expect(removed).toBeVisible({ timeout: API_WRITE });
  await expect(removed.locator("..")).toBeFocused();
  await expect(list(page).getByRole("listitem")).toHaveCount(1);
  expect(await stored(request)).toHaveLength(1);
});

test("the only consultant can neither leave nor step down", async ({
  page,
  request,
}) => {
  await put(request, sam);
  await openPeople(page);
  await expect(
    page.getByText("The only consultant. Add another before removing this one."),
  ).toBeVisible();
  await expect(button(page, "Leave this engagement")).toHaveCount(0);
  await button(page, "Edit Consultant").click();
  await expect(page.getByRole("radio", { name: /^Stakeholder/ })).toBeDisabled();
});

test("stepping down warns first, and takes the controls away at once", async ({
  page,
  request,
}) => {
  await listOnlyThis(page);
  await put(request, carla);
  await openPeople(page);
  await button(page, "Edit Consultant").click();
  await page.getByRole("radio", { name: /^Stakeholder/ }).check();
  await expect(
    banner(page, "Only another consultant can change it back."),
  ).toBeVisible();
  await button(page, "Give up consultant role").click();
  await expect(banner(page, "Consultant was saved.")).toBeVisible({
    timeout: API_WRITE,
  });
  await expect(button(page, "Add person")).toHaveCount(0);
  await expect(list(page).getByRole("button")).toHaveCount(0);
  await expect(button(page, "consultant")).toBeVisible();

  // The limit is this engagement's: its card, and not the list around it.
  await page.getByRole("link", { name: "Ontology-Teleology Studio" }).click();
  const card = page
    .locator('[data-slot="engagement-row"]')
    .filter({ hasText: engagementName });
  await expect(card).toBeVisible();
  await expect(button(card, "More actions")).toHaveCount(0);
  await expect(button(page, "New engagement")).toBeVisible();

  // Undo it, so that the clean-up may delete the engagement.
  const down: ParticipantInput = {
    userId: consultant["X-OTS-User-Id"],
    displayName: "Consultant",
    role: "stakeholder",
    functionUnits: [],
  };
  await put(request, { ...down, role: "consultant" }, down, asCarla);
});

test("a consultant can leave once another is there", async ({ page, request }) => {
  await put(request, carla);
  await openPeople(page);
  await button(page, "Leave this engagement").click();
  const dialog = page.getByRole("dialog", { name: "Leave this engagement?" });
  await expect(dialog).toContainText("only another consultant can add you again");
  await button(dialog, "Leave engagement").click();
  await expect(page).toHaveURL(/\/engagements$/, { timeout: API_WRITE });
  expect(await stored(request, asCarla)).toEqual(["Alex Morgan|consultant|"]);
  const me = {
    userId: consultant["X-OTS-User-Id"],
    displayName: "Consultant",
    role: "consultant" as const,
    functionUnits: [],
  };
  await put(request, me, undefined, asCarla);
});

test("a stakeholder sees the list and no control", async ({ page, request }) => {
  await put(request, sam);
  await openPeople(page);
  await expect(button(page, "Add person")).toBeVisible();
  await switchRole(page, "consultant", "stakeholder");
  await expect(list(page).getByRole("listitem")).toHaveCount(2);
  await expect(list(page)).toContainText("Stakeholder(you)");
  await expect(list(page)).toContainText("Sales");
  await expect(button(page, "Add person")).toHaveCount(0);
  await expect(list(page).getByRole("button")).toHaveCount(0);
});

test("refused, unavailable and saved read differently, and the text stays", async ({
  page,
  request,
}) => {
  await put(request, sam);
  await openPeople(page);
  await button(page, "Edit Stakeholder").click();
  const name = page.getByLabel("Name on this engagement");
  await name.fill("Sam Hill");
  await page.getByRole("checkbox", { name: "Finance" }).check();

  await page.route(participantUrl(sam.userId), (route) => route.abort());
  await button(page, "Save changes").click();
  await expect(
    banner(page, "The service did not answer, so this may not have been saved."),
  ).toBeVisible({ timeout: API_WRITE });
  await expect(name).toHaveValue("Sam Hill");
  await page.unroute(participantUrl(sam.userId));

  // Someone else saves first.
  await put(request, { ...sam, functionUnits: ["operations"] }, sam);
  await button(page, "Save changes").click();
  const refused = banner(page, "Not saved: This person was changed by someone else");
  await expect(refused).toContainText(
    "Now stored: Stakeholder, stakeholder, Operations.",
    { timeout: API_WRITE },
  );
  await expect(name).toHaveValue("Sam Hill");
  expect(await stored(request)).toContain("Stakeholder|stakeholder|operations");

  await button(page, "Save changes").click();
  await expect(banner(page, "Sam Hill was saved.")).toBeVisible({
    timeout: API_WRITE,
  });
  expect(await stored(request)).toContain("Sam Hill|stakeholder|sales,finance");

  // Someone else removed them.
  await button(page, "Edit Sam Hill").click();
  const gone = await request.delete(participantUrl(sam.userId), {
    headers: consultant,
  });
  expect(gone.status()).toBe(200);
  await button(page, "Save changes").click();
  await expect(
    banner(page, "Sam Hill is no longer on this engagement."),
  ).toBeVisible({ timeout: API_WRITE });
  await expect(list(page).getByRole("listitem")).toHaveCount(1);
});

test("someone removed or demoted meanwhile is told which", async ({
  page,
  request,
}) => {
  const me: ParticipantInput = {
    userId: consultant["X-OTS-User-Id"],
    displayName: "Consultant",
    role: "consultant",
    functionUnits: [],
  };
  await put(request, carla);
  await put(request, sam);
  await openPeople(page);
  await button(page, "Edit Stakeholder").click();
  await put(request, { ...me, role: "stakeholder" }, me, asCarla);
  await button(page, "Save changes").click();
  await expect(
    banner(page, "You are no longer a consultant on this engagement"),
  ).toBeVisible({ timeout: API_WRITE });
  await expect(button(page, "Add person")).toHaveCount(0);

  // The page catches up when its window is used again.
  await put(request, me, { ...me, role: "stakeholder" }, asCarla);
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  await expect(button(page, "Add person")).toBeVisible();

  // Demoted between opening the page and looking for someone to add.
  await put(request, { ...me, role: "stakeholder" }, me, asCarla);
  await button(page, "Add person").click();
  await expect(
    banner(page, "You are no longer a consultant on this engagement"),
  ).toBeVisible();
  await expect(page.getByRole("dialog")).toHaveCount(0);

  await put(request, me, { ...me, role: "stakeholder" }, asCarla);
  await openPeople(page);
  await button(page, "Remove Stakeholder").click();
  const gone = await request.delete(participantUrl(me.userId), {
    headers: asCarla,
  });
  expect(gone.status()).toBe(200);
  await button(page, "Remove person").click();
  await expect(
    page.getByText("You are no longer on this engagement"),
  ).toBeVisible({ timeout: API_WRITE });
  expect(await stored(request, asCarla)).toHaveLength(2);

  await put(request, me, undefined, asCarla);
  await openPeople(page);
  await request.delete(participantUrl(me.userId), { headers: asCarla });
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  await expect(
    page.getByText("You are no longer on this engagement"),
  ).toBeVisible();
  await put(request, me, undefined, asCarla);
});

test("a change of scope reaches an open app when its window is used again", async ({
  page,
  request,
}) => {
  await rowInReview(request, "finance");
  await put(request, sam);
  await page.goto(`/engagements/${engagementId}/review`);
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await switchRole(page, "consultant", "stakeholder");
  const approve = reviewRow(page, "Finance").getByRole("button", {
    name: "Approve",
  });
  await expect(button(page, "stakeholder")).toBeVisible();
  await expect(approve).toHaveCount(0);
  await put(request, { ...sam, functionUnits: ["finance"] }, sam);
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  await expect(approve).toBeVisible();

  // And when they go to another page of the engagement.
  await page
    .getByRole("link", { name: "Engagement settings and governance" })
    .click();
  await expect(page.getByRole("link", { name: "Open people" })).toBeVisible();
  await put(request, sam, { ...sam, functionUnits: ["finance"] });
  await page.goBack();
  await expect(reviewRow(page, "Finance")).toBeVisible();
  await expect(approve).toHaveCount(0);
});

test("the engagement list is that of whoever is using it", async ({ page }) => {
  await listOnlyThis(page);
  await page.goto("/engagements");
  const card = page
    .locator('[data-slot="engagement-row"]')
    .filter({ hasText: engagementName });
  await expect(card).toBeVisible();
  await expect(button(page, "New engagement")).toBeVisible();
  await switchRole(page, "consultant", "stakeholder");
  await expect(page.getByText("0 engagements")).toBeVisible();
  await expect(card).toHaveCount(0);
  await expect(button(page, "New engagement")).toHaveCount(0);
});

for (const width of [390, 1280]) {
  test(`everything is reachable at ${width} px`, async ({ page, request }) => {
    await put(request, {
      ...sam,
      displayName: "Maximiliana Featherstonehaugh-Cholmondeley of Operations",
      functionUnits: ["sales", "finance", "operations"],
    });
    await page.setViewportSize({ width, height: 800 });
    await openPeople(page);
    const overflow = (): Promise<number> =>
      page.evaluate(
        () =>
          document.documentElement.scrollWidth -
          document.documentElement.clientWidth,
      );
    expect(await overflow()).toBeLessThanOrEqual(0);
    // Nothing sticks out of its own row either.
    const clipped = await list(page)
      .getByRole("listitem")
      .evaluateAll((rows) =>
        rows.map((row) => row.scrollWidth - row.clientWidth),
      );
    expect(clipped).toEqual([0, 0]);
    for (const control of await list(page).getByRole("button").all()) {
      await control.scrollIntoViewIfNeeded();
      await expect(control).toBeInViewport({ ratio: 1 });
    }
    await button(page, "Add person").click();
    const dialog = page.getByRole("dialog", { name: "Add a person" });
    // Once the people are in, and have moved everything below them.
    await expect(dialog.getByText(/^Showing \d+ of \d+/)).toBeVisible();
    const box = await dialog.boundingBox();
    expect(box && box.x >= 0 && box.x + box.width <= width).toBe(true);
    expect(box && box.y >= 0 && box.y + box.height <= 800).toBe(true);
    const add = button(dialog, "Add to engagement");
    await add.scrollIntoViewIfNeeded();
    await expect(add).toBeInViewport({ ratio: 1 });
  });
}
