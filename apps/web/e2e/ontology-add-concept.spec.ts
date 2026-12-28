import {
  expect,
  test,
  type APIRequestContext,
  type Page,
} from "@playwright/test";
import {
  addParticipant,
  createEngagement,
  deleteEngagement,
  demoIdentityHeaders,
} from "./lib/api";
import { endpoint } from "../lib/config/endpoints";
import { BASELINE_LOAD } from "../lib/testing/budgets";
import type { Engagement, OntologyGraph, OwlClass } from "../lib/types";

/**
 * Plan S16 (F3): a consultant adds a business concept to a custom process, and
 * can correct it. No action on the page loses what is typed.
 */

const API = endpoint("profiles.e2e.api");
const headers = demoIdentityHeaders("consultant");
const CUSTOM = "custom-claims-intake";
const OWN_FUNCTION = "custom-claims-desk";
const CLASSES_URL = `**/api/v1/ontology/*/${CUSTOM}/classes`;

let engagementId: string;
let config: { enterpriseFunctions: object[]; valueStreams: object[] };

async function configure(
  request: APIRequestContext,
  data: object,
): Promise<void> {
  const reply = await request.patch(
    `${API}/api/v1/engagements/${engagementId}/config`,
    { headers, data: { industry: "generic", autoLoadTemplates: true, ...data } },
  );
  expect(reply.status(), await reply.text()).toBe(200);
}

test.beforeEach(async ({ request }) => {
  engagementId = await createEngagement(request, {
    apiBase: API,
    headers,
    name: `Concepts ${Date.now()}`,
  });
  const reply = await request.get(
    `${API}/api/v1/engagements/${engagementId}`,
    { headers },
  );
  const engagement = (await reply.json()) as Engagement;
  config = {
    enterpriseFunctions: [
      ...(engagement.enterpriseFunctions ?? []),
      { id: OWN_FUNCTION, label: "Claims desk", isCustom: true },
    ],
    valueStreams: [
      { type: "o2c", label: "Order to Cash", enabled: true },
      {
        type: CUSTOM,
        label: "Claims Intake",
        enabled: true,
        origin: "custom",
      },
      ...["p2p", "c2m", "h2r", "t2r"].map((type) => ({
        type,
        label: type,
        enabled: false,
      })),
    ],
  };
  await configure(request, config);
});

test.afterEach(async ({ request }) => {
  await deleteEngagement(request, { apiBase: API, headers, engagementId });
});

const button = (page: Page, name: string) =>
  page.getByRole("button", { name, exact: true });
const addForm = (page: Page) =>
  page.getByRole("form", { name: "New business concept" });
const editForm = (page: Page) =>
  page.getByRole("form", { name: "Business concept", exact: true });
const newName = (page: Page) => addForm(page).getByLabel("Name");
const conceptName = (page: Page) => editForm(page).getByLabel("Name");
/** A concept in the list. Its button also carries the concept's `ots:` id. */
const listed = (page: Page, label: string) =>
  page.getByRole("button", { name: new RegExp(`^${label}.*ots:`) });

/** What is stored, not only what is on the screen. */
async function stored(
  request: APIRequestContext,
  stream = CUSTOM,
): Promise<Record<string, OwlClass>> {
  const reply = await request.get(
    `${API}/api/v1/ontology/${engagementId}/${stream}`,
    { headers },
  );
  expect(reply.status()).toBe(200);
  const graph = (await reply.json()) as OntologyGraph;
  return Object.fromEntries(graph.classes.map((item) => [item.label, item]));
}

async function open(page: Page): Promise<void> {
  await page.goto(`/engagements/${engagementId}/streams/${CUSTOM}/ontology`);
  await expect(listed(page, "Business concept")).toBeVisible({
    timeout: BASELINE_LOAD,
  });
}

async function openAddForm(page: Page): Promise<void> {
  await button(page, "Add business concept").click();
  await expect(newName(page)).toBeFocused();
}

test("a concept is added to a custom process and is there after a reload", async ({
  page,
  request,
}) => {
  await open(page);
  await expect(
    page.getByText(/^Custom process — add business concepts here/),
  ).toBeVisible();
  await openAddForm(page);
  await newName(page).fill("Endorsement");
  await addForm(page).getByLabel("Owning function").click();
  await page.getByRole("option", { name: "Claims desk" }).click();
  await expect(addForm(page).getByLabel("Owning function")).toContainText(
    "Claims desk",
  );
  await button(page, "Add concept").click();
  await expect(page.getByText("Added “Endorsement”.")).toBeInViewport({
    ratio: 1,
  });
  await expect(addForm(page)).toBeHidden();
  await expect(conceptName(page)).toHaveValue("Endorsement");
  await expect(editForm(page).getByLabel("Owning function")).toContainText(
    "Claims desk",
  );
  // Two concepts: the invitation to start has done its work.
  await expect(page.getByText(/^Custom process —/)).toBeHidden();

  await page.reload();
  await expect(listed(page, "Endorsement")).toBeVisible({
    timeout: BASELINE_LOAD,
  });
  await expect(listed(page, "Endorsement")).not.toContainText("No fn");
  await expect(listed(page, "Business concept")).toContainText("No fn");
  expect((await stored(request)).Endorsement.functionUnit).toBe(OWN_FUNCTION);
});

test("refused by the rules, name taken and unavailable read differently", async ({
  page,
  request,
}) => {
  await open(page);
  await openAddForm(page);
  const add = button(page, "Add concept");
  const kept = async (name: string): Promise<void> => {
    await expect(newName(page)).toHaveValue(name);
    await expect(newName(page)).toBeEnabled();
    expect(Object.keys(await stored(request))).toEqual(["Business concept"]);
  };

  await add.click();
  await expect(page.getByText("A business concept needs a name.")).toBeInViewport(
    { ratio: 1 },
  );
  await expect(page.getByText("Refused by the data model rules")).toBeVisible();
  await kept("");

  // A template's name, in a process nobody has opened yet.
  await newName(page).fill("Establish customer management measures");
  await add.click();
  await expect(
    page.getByText(/already exists in Order to Cash\. Use another name/),
  ).toBeInViewport({ ratio: 1 });
  await expect(page.getByText("A business concept needs a name.")).toBeHidden();
  await kept("Establish customer management measures");

  await page.route(CLASSES_URL, (route) =>
    route.fulfill({
      status: 503,
      json: { detail: "The data service did not answer." },
    }),
  );
  await newName(page).fill("Endorsement");
  await add.click();
  const down = page.getByRole("alert").filter({
    hasText: "Data service unavailable",
  });
  await expect(down).toBeInViewport({ ratio: 1 });
  await expect(down).toContainText("may not have been stored");
  await expect(page.getByText(/already exists/)).toBeHidden();
  await kept("Endorsement");
  await page.unroute(CLASSES_URL);

  // While it is being stored, nothing can be sent twice.
  let release = (): void => undefined;
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route(CLASSES_URL, async (route) => {
    await held;
    await route.continue();
  });
  await add.click();
  const saving = addForm(page).getByRole("button", { name: "Saving…" });
  await expect(saving).toBeDisabled();
  await expect(newName(page)).toBeDisabled();
  await expect(button(page, "Cancel")).toBeDisabled();
  release();
  await expect(page.getByText("Added “Endorsement”.")).toBeVisible();
});

test("a concept is renamed, gets an owner and loses it again", async ({
  page,
  request,
}) => {
  await open(page);
  const save = button(page, "Save concept");
  const owner = editForm(page).getByLabel("Owning function");
  const saved = page.getByText("Business concept saved.");
  await expect(save).toBeDisabled();
  await conceptName(page).fill("Claim");
  await owner.click();
  await page.getByRole("option", { name: "Finance" }).click();
  await save.click();
  await expect(saved).toBeInViewport({ ratio: 1 });
  await expect(listed(page, "Claim")).toBeVisible();
  expect((await stored(request)).Claim.functionUnit).toBe("finance");

  await owner.click();
  await page.getByRole("option", { name: "Not assigned" }).click();
  await expect(save).toBeEnabled();
  await save.click();
  await expect(save).toBeDisabled();
  await expect(saved).toBeVisible();
  expect((await stored(request)).Claim.functionUnit).toBeNull();

  await conceptName(page).fill("Never saved");
  await button(page, "Discard changes").click();
  await expect(conceptName(page)).toHaveValue("Claim");
  expect(Object.keys(await stored(request))).toEqual(["Claim"]);
});

test("adding or opening another concept saves the open one first", async ({
  page,
  request,
}) => {
  await open(page);
  const names = async () => Object.keys(await stored(request)).sort();

  await conceptName(page).fill("Claim");
  // Another tab of the inspector keeps the text.
  await page.getByRole("tab", { name: "Links" }).click();
  await page.getByRole("tab", { name: "Details" }).click();
  await expect(conceptName(page)).toHaveValue("Claim");

  await openAddForm(page);
  await newName(page).fill("Endorsement");
  await button(page, "Add concept").click();
  await expect(
    page.getByText("Added “Endorsement”. Your changes to “Claim” were saved."),
  ).toBeVisible();
  expect(await names()).toEqual(["Claim", "Endorsement"]);

  // Refused: the other concept is not opened and the text stays.
  await conceptName(page).fill("claim");
  await listed(page, "Claim").click();
  await expect(
    page.getByText(
      /^“Claim” was not opened, because your changes to “Endorsement” are not saved\. “Claim” already exists in Claims Intake/,
    ),
  ).toBeInViewport({ ratio: 1 });
  await expect(conceptName(page)).toHaveValue("claim");
  // Nor is a new one added.
  await openAddForm(page);
  await newName(page).fill("Policy");
  await button(page, "Add concept").click();
  await expect(
    page.getByText(
      /^The concept was not added, because your changes to “Endorsement” are not saved/,
    ),
  ).toBeVisible();
  // Nor is the old text validated.
  await button(page, "Validate data model").click();
  await expect(
    page.getByText(/^The data model was not validated, because your changes/),
  ).toBeVisible();
  expect(await names()).toEqual(["Claim", "Endorsement"]);

  await conceptName(page).fill("Rider");
  await listed(page, "Claim").click();
  await expect(page.getByText("Your changes to “Rider” were saved.")).toBeVisible();
  await expect(conceptName(page)).toHaveValue("Claim");
  await expect(newName(page)).toHaveValue("Policy");
  expect(await names()).toEqual(["Claim", "Rider"]);

  await conceptName(page).fill("Claim file");
  await button(page, "Validate data model").click();
  await expect(page.getByText("Data model looks consistent.")).toBeVisible();
  expect(await names()).toEqual(["Claim file", "Rider"]);
});

test("leaving the page saves both forms, or stays and says why", async ({
  page,
  request,
}) => {
  await open(page);
  await conceptName(page).fill("Claim");
  await openAddForm(page);
  await newName(page).fill("Establish customer management measures");
  const away = page.getByRole("link", { name: /^O2C/ });
  await away.click();
  await expect(
    page.getByText(/^This page stays open\. .*already exists in Order to Cash/),
  ).toBeInViewport({ ratio: 1 });
  await expect(page).toHaveURL(new RegExp(`${CUSTOM}/ontology$`));

  await newName(page).fill("Endorsement");
  await away.click();
  await expect(page).not.toHaveURL(new RegExp(`${CUSTOM}/ontology$`));
  expect(Object.keys(await stored(request)).sort()).toEqual([
    "Claim",
    "Endorsement",
  ]);
});

test("a function that was removed meanwhile is refused by the rules", async ({
  page,
  request,
}) => {
  await open(page);
  await openAddForm(page);
  await newName(page).fill("Endorsement");
  await addForm(page).getByLabel("Owning function").click();
  await page.getByRole("option", { name: "Claims desk" }).click();
  await configure(request, {
    ...config,
    enterpriseFunctions: config.enterpriseFunctions.slice(0, -1),
  });
  await button(page, "Add concept").click();
  await expect(
    page.getByText("The owning function is not in this engagement's directory."),
  ).toBeInViewport({ ratio: 1 });
  expect(Object.keys(await stored(request))).toEqual(["Business concept"]);
});

test("a stakeholder is not offered the control", async ({ page, request }) => {
  const sam = demoIdentityHeaders("stakeholder");
  await addParticipant(request, {
    apiBase: API,
    headers,
    engagementId,
    participant: {
      userId: sam["X-OTS-User-Id"],
      displayName: sam["X-OTS-User-Name"],
      role: "stakeholder",
      functionUnits: ["sales"],
    },
  });
  await open(page);
  // Typed as a consultant: it must not hold someone who cannot save it.
  await openAddForm(page);
  await newName(page).fill("Endorsement");
  await page.getByRole("button", { name: /consultant/i }).click();
  await page.getByRole("menuitemradio", { name: "Stakeholder" }).click();
  await expect(
    page.getByText(
      "Custom process — a consultant adds the business concepts here.",
    ),
  ).toBeVisible({ timeout: BASELINE_LOAD });
  await expect(button(page, "Add business concept")).toHaveCount(0);
  await expect(addForm(page)).toHaveCount(0);
  await page.keyboard.press("Escape");
  await expect(page.locator("[data-base-ui-inert]")).toHaveCount(0);
  await page.getByRole("link", { name: /^O2C/ }).click();
  await expect(page).not.toHaveURL(new RegExp(`${CUSTOM}/ontology$`));
  expect(Object.keys(await stored(request))).toEqual(["Business concept"]);
});
