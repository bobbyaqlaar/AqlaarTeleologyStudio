import {
  expect,
  test,
  type APIRequestContext,
  type APIResponse,
  type Locator,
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
 * can correct it. No action on the page loses what is typed. PB-156: and can
 * remove it, while nothing links to it.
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

const button = (page: Page | Locator, name: string) =>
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

async function addStakeholder(request: APIRequestContext): Promise<void> {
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
}

async function becomeStakeholder(page: Page): Promise<void> {
  await page.getByRole("button", { name: /consultant/i }).click();
  await page.getByRole("menuitemradio", { name: "Stakeholder" }).click();
}

/** Calls a data model route of the custom process, past the screen. */
async function send(
  request: APIRequestContext,
  path: string,
  data: object,
): Promise<APIResponse> {
  const reply = await request.post(
    `${API}/api/v1/ontology/${engagementId}/${CUSTOM}/${path}`,
    { headers, data },
  );
  expect(reply.ok(), await reply.text()).toBe(true);
  return reply;
}

async function addClaim(request: APIRequestContext): Promise<OwlClass> {
  const reply = await send(request, "classes", {
    label: "Claim",
    functionUnit: "sales",
  });
  return (await reply.json()) as OwlClass;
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
  await addStakeholder(request);
  await open(page);
  // Typed as a consultant: it must not hold someone who cannot save it.
  await openAddForm(page);
  await newName(page).fill("Endorsement");
  await becomeStakeholder(page);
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

const removeDialog = (page: Page) =>
  page.getByRole("dialog", { name: "Remove “Claim”?" });

test("an added concept is removed after a question, and stays gone", async ({
  page,
  request,
}) => {
  const claim = await addClaim(request);
  await page.route("**/draft-ontology-links", (route) =>
    route.fulfill({
      json: {
        bpmnLinks: [
          {
            classUri: claim.uri,
            classLabel: "Claim",
            taskId: "Task_1",
            taskName: "Register",
            rationale: "Same thing",
          },
        ],
        conceptMappings: [
          {
            classUri: claim.uri,
            classLabel: "Claim",
            conceptUri: "http://ots.local/thesaurus/apqc/10.3",
            conceptLabel: "Maintain assets",
            rationale: "Same thing",
          },
        ],
        source: "stub",
      },
    }),
  );
  await open(page);
  await expect(page.getByRole("tab", { name: "AI (2)" })).toBeVisible();
  // The concept that came with the process cannot be removed.
  await listed(page, "Business concept").click();
  await expect(conceptName(page)).toHaveValue("Business concept");
  await expect(button(page, "Remove concept")).toHaveCount(0);

  await listed(page, "Claim").click();
  await conceptName(page).fill("Never saved");
  await button(page, "Remove concept").click();
  await expect(removeDialog(page)).toContainText("This cannot be undone.");
  await expect(removeDialog(page)).toContainText("unsaved changes");
  await button(removeDialog(page), "Cancel").click();
  await expect(removeDialog(page)).toBeHidden();
  await expect(button(page, "Remove concept")).toBeFocused();
  await expect(conceptName(page)).toHaveValue("Never saved");
  expect(Object.keys(await stored(request)).sort()).toEqual([
    "Business concept",
    "Claim",
  ]);

  await button(page, "Remove concept").click();
  // While it runs, it cannot be sent twice or closed.
  let release = (): void => undefined;
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route(`${CLASSES_URL}/remove`, async (route) => {
    await held;
    await route.continue();
  });
  await button(removeDialog(page), "Remove concept").click();
  await expect(button(removeDialog(page), "Removing…")).toBeDisabled();
  await expect(button(removeDialog(page), "Cancel")).toBeDisabled();
  await page.keyboard.press("Escape");
  await expect(removeDialog(page)).toBeVisible();
  release();

  const removed = page.getByText("Removed “Claim”.");
  await expect(removed).toBeInViewport({ ratio: 1 });
  await expect(removeDialog(page)).toBeHidden();
  await expect(
    page.locator("[tabindex='-1']:focus").getByText("Removed “Claim”."),
  ).toBeVisible();
  await expect(listed(page, "Claim")).toHaveCount(0);
  await expect(conceptName(page)).toHaveValue("Business concept");
  // Nor is a link to it still suggested.
  await expect(page.getByRole("tab", { name: "AI suggestions" })).toBeVisible();
  // What was typed for it is gone too, so nothing holds the page.
  await expect(button(page, "Discard changes")).toHaveCount(0);

  await page.reload();
  await expect(listed(page, "Business concept")).toBeVisible({
    timeout: BASELINE_LOAD,
  });
  await expect(listed(page, "Claim")).toHaveCount(0);
  expect(Object.keys(await stored(request))).toEqual(["Business concept"]);
});

test("a concept in use stays, and the screen says what links to it", async ({
  page,
  request,
}) => {
  const claim = await addClaim(request);
  await send(request, "concept-mapping", {
    classUri: claim.uri,
    conceptUri: "http://ots.local/thesaurus/apqc/10.3",
  });
  await open(page);
  await listed(page, "Claim").click();
  const remove = async (): Promise<void> => {
    await button(page, "Remove concept").click();
    await button(removeDialog(page), "Remove concept").click();
    await expect(removeDialog(page)).toBeHidden();
  };

  await page.route(`${CLASSES_URL}/remove`, (route) =>
    route.fulfill({
      status: 503,
      json: { detail: "The data service did not answer." },
    }),
  );
  await remove();
  await expect(
    page.getByRole("alert").filter({ hasText: "may or may not have been" }),
  ).toBeInViewport({ ratio: 1 });
  await page.unroute(`${CLASSES_URL}/remove`);

  await remove();
  await expect(
    page.getByText(
      "“Claim” is in use. Thesaurus concepts: “apqc/10.3” (remove the mapping).",
    ),
  ).toBeInViewport({ ratio: 1 });
  await expect(page.getByText("may or may not have been")).toBeHidden();
  await expect(conceptName(page)).toHaveValue("Claim");
  expect((await stored(request)).Claim.mappedConcepts).toHaveLength(1);

  await button(page, "Remove concept mapping").click();
  await expect(page.getByText("Concept mapping removed.")).toBeVisible();
  await remove();
  await expect(page.getByText("Removed “Claim”.")).toBeVisible();
  expect(Object.keys(await stored(request))).toEqual(["Business concept"]);
});

test("a concept someone else removed leaves the list, and a stakeholder removes none", async ({
  page,
  request,
}) => {
  const claim = await addClaim(request);
  await open(page);
  await listed(page, "Claim").click();
  await button(page, "Remove concept").click();
  await send(request, "classes/remove", { uri: claim.uri });
  await button(removeDialog(page), "Remove concept").click();
  await expect(
    page.getByText("This concept was already removed."),
  ).toBeInViewport({ ratio: 1 });
  await expect(listed(page, "Claim")).toHaveCount(0);

  await addClaim(request);
  await addStakeholder(request);
  await page.reload();
  await listed(page, "Claim").click({ timeout: BASELINE_LOAD });
  await expect(button(page, "Remove concept")).toBeVisible();
  await becomeStakeholder(page);
  await expect(listed(page, "Claim")).toBeVisible({ timeout: BASELINE_LOAD });
  await page.keyboard.press("Escape");
  await listed(page, "Claim").click();
  // Their function owns it, so they may edit it.
  await expect(conceptName(page)).toBeEnabled();
  await expect(conceptName(page)).toHaveValue("Claim");
  await expect(button(page, "Remove concept")).toHaveCount(0);
});
