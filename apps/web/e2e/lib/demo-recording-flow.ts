import { expect, type APIRequestContext, type BrowserContext, type Page } from "@playwright/test";

import { endpoint } from "../../lib/config/endpoints";

const API = endpoint("profiles.e2e.api");

/** Shared Playwright flow matching docs/DemoScript.md (create, load O2C+P2P,
 * process / ontology / teleology discovery, join, sign-off). */

export async function pickOption(
  page: Page,
  option: string | RegExp,
): Promise<void> {
  await page.getByRole("option", { name: option }).click();
}

export interface CreateEngagementViaUiOptions {
  name?: string;
  client?: string;
  industry?: string | RegExp;
  skipGoto?: boolean;
}

export async function createEngagementViaUi(
  page: Page,
  opts: CreateEngagementViaUiOptions = {},
): Promise<void> {
  if (!opts.skipGoto) {
    await page.goto("/engagements");
  }
  await page.getByRole("button", { name: "New engagement" }).click();
  await page
    .locator("#engagement-name")
    .fill(opts.name ?? `E2E Telecom ${Date.now()}`);
  await page.locator("#engagement-client").fill(opts.client ?? "Playwright Corp");
  await page.locator("#engagement-industry").click();
  await pickOption(page, opts.industry ?? "Telecom (TM Forum eTOM)");
  await page.getByRole("button", { name: "Create and open streams" }).click();
  await expect(page).toHaveURL(/\/engagements\/eng-[a-f0-9]+\/streams$/);
}

export interface DemoFlowOptions {
  clientName?: string;
  engagementName?: string;
  includeExports?: boolean;
  /** When true, skip DELETE so the engagement remains for inspection. */
  keepEngagement?: boolean;
}

export async function loadO2cAndP2pBaselines(page: Page): Promise<void> {
  const o2cCard = page
    .locator('[data-slot="card"]')
    .filter({ hasText: "O2C · Order to Cash" });
  await o2cCard.getByRole("button", { name: "Load baseline" }).click();
  await expect(o2cCard.getByText("Loaded", { exact: true })).toBeVisible();

  const p2pCard = page
    .locator('[data-slot="card"]')
    .filter({ hasText: "P2P · Procure to Pay" });
  await p2pCard.getByRole("button", { name: "Load baseline" }).click();
  await expect(p2pCard.getByText("Loaded", { exact: true })).toBeVisible();
}

/** Track A — value stream: tag a process step with function + system. */
export async function discoverValueStream(page: Page): Promise<void> {
  await page.getByRole("button", { name: "BPMN diagram" }).click();
  await expect(page.locator(".djs-container")).toBeVisible({ timeout: 30_000 });
  const taskButton = page.getByRole("button", {
    name: /^Develop Sales Proposal(?: Sales| Untagged)?$/,
  });
  await expect(taskButton).toBeVisible({ timeout: 30_000 });
  await taskButton.click();
  await expect(page.getByText("Selected step")).toBeVisible();

  await page.locator("#function-unit").click();
  await pickOption(page, "Sales");
  await expect(taskButton.getByText("Sales", { exact: true })).toBeVisible();

  const systemsPanel = page
    .locator("div")
    .filter({ hasText: /^Systems/ })
    .filter({ has: page.getByText("Add system…") })
    .last();
  await page.getByText("Add system…").click();
  await pickOption(page, /^Salesforce/);
  await expect(systemsPanel.getByText("Salesforce")).toBeVisible();
}

/** Track B — ontology: live SPARQL graph + thesaurus map. */
export async function discoverOntology(page: Page): Promise<void> {
  await expect(page.getByText("Loading ontology from Fuseki…")).toBeHidden({
    timeout: 90_000,
  });
  await expect(page.getByText("Thesaurus", { exact: true })).toBeVisible({
    timeout: 30_000,
  });
  await page.getByPlaceholder("Search concepts…").fill("order");
  const mapButton = page.getByRole("button", { name: "Map" }).first();
  await expect(mapButton).toBeVisible();
  await mapButton.click();
  await expect(page.getByText(/Mapped .+ to thesaurus concept\./)).toBeVisible();
}

/** Track C — teleology: capture a goal and submit for review. */
export async function discoverTeleology(page: Page): Promise<void> {
  await expect(page.getByText("Stream teleology")).toBeVisible();
  await page.getByPlaceholder("Add goal…").fill("Cut order cycle time by 30%");
  await page.getByPlaceholder("Add goal…").press("Enter");
  await expect(page.getByText("Cut order cycle time by 30%")).toBeVisible();
  await page.getByRole("button", { name: "Save row" }).click();
  await expect(page.getByText("Teleology row saved.")).toBeVisible();
  await page.getByRole("button", { name: "Submit for review" }).click();
  await expect(
    page.getByText("Submitted for stakeholder review."),
  ).toBeVisible();
}

export async function runDemoRecordingFlow(
  page: Page,
  request: APIRequestContext,
  options: DemoFlowOptions = {},
): Promise<string | null> {
  const clientName = options.clientName ?? "Playwright Corp";
  const engagementName =
    options.engagementName ?? `E2E Telecom ${Date.now()}`;
  let engagementId: string | null = null;

  // Scene 2 — Sit with the client (create engagement)
  await createEngagementViaUi(page, {
    name: engagementName,
    client: clientName,
  });
  const match = page.url().match(/\/engagements\/(eng-[a-f0-9]+)\//);
  engagementId = match?.[1] ?? null;

  // Scene 3 — Open the spine (load O2C + P2P)
  await loadO2cAndP2pBaselines(page);
  const o2cCard = page
    .locator('[data-slot="card"]')
    .filter({ hasText: "O2C · Order to Cash" });

  await o2cCard.getByRole("button", { name: "Edit process" }).click();
  await expect(page).toHaveURL(/\/streams\/o2c\/process$/);

  // Scene 4 Track A — Value stream (process tagging; BPMN tab)
  await discoverValueStream(page);

  // Scene 4 Track B — Ontology + thesaurus
  await page.getByRole("link", { name: "Ontology", exact: true }).click();
  await expect(page).toHaveURL(/\/ontology$/);
  await discoverOntology(page);

  // Scene 4 Track C — Teleology
  await page.getByRole("link", { name: "Continue to teleology" }).click();
  await expect(page).toHaveURL(/\/teleology$/);
  await discoverTeleology(page);

  // Scene 5 — Put the three together (Reality ↔ Objectives)
  await page.getByRole("link", { name: "Reality ↔ Objectives" }).click();
  await expect(page).toHaveURL(/\/reality$/);
  await expect(
    page.getByRole("heading", { name: "Reality ↔ Objectives" }),
  ).toBeVisible();
  await expect(page.getByText("Baseline", { exact: true })).toBeVisible();
  await expect(page.getByText("Enterprise reality", { exact: true })).toBeVisible();
  await expect(page.locator('[data-slot="ask-rail"]')).toBeVisible({
    timeout: 30_000,
  });

  // Scene 5 — Workshop (facilitator join of the three tracks)
  await page.getByRole("link", { name: "Workshop mode" }).click();
  await expect(page).toHaveURL(/\/workshop$/);
  await expect(
    page.getByRole("heading", { name: "Prepare the session" }),
  ).toBeVisible();
  await page.getByRole("checkbox").first().check();
  await page.getByRole("button", { name: "Start session" }).click();
  await expect(page.getByText("Stakeholder workshop")).toBeVisible();
  await expect(page.getByText(/1 \/ \d+/)).toBeVisible();
  await page
    .locator("footer")
    .getByRole("button", { name: "Next", exact: true })
    .click();
  await expect(page.getByText(/2 \/ \d+/)).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Order to Cash" }),
  ).toBeVisible();
  await page
    .locator("footer")
    .getByRole("button", { name: "Next", exact: true })
    .click();
  await expect(page.getByText(/3 \/ \d+/)).toBeVisible();
  await page.getByRole("link", { name: "Exit" }).click();
  await expect(page).toHaveURL(
    new RegExp(`/engagements/${engagementId ?? "eng-"}[^/]*$`),
  );

  // Scene 6 — Alignment + bridge gaps
  await page.getByRole("link", { name: "Alignment", exact: true }).click();
  await expect(page).toHaveURL(/\/alignment$/);
  await page.getByRole("button", { name: "Bridge gaps with AI" }).click();
  await expect(
    page.getByText(/AI drafted \d+ solution option\(s\)/),
  ).toBeVisible({ timeout: 120_000 });

  // Scene 6 — Initiatives
  await page.getByRole("link", { name: "Initiatives", exact: true }).click();
  await expect(page).toHaveURL(/\/initiatives$/);
  await page.getByRole("button", { name: "Draft initiatives with AI" }).click();
  await expect(
    page.getByText(/AI drafted \d+ initiative candidate\(s\)/),
  ).toBeVisible({ timeout: 120_000 });

  // Scene 6 — Stakeholder approval
  await page.getByRole("link", { name: "Review", exact: true }).click();
  await expect(page).toHaveURL(/\/review$/);
  await expect(
    page.locator('ol[aria-label="Engagement progress"] svg.lucide-check'),
  ).toHaveCount(4);

  const queueItem = page
    .locator("tr")
    .filter({ hasText: "O2C stream teleology" });
  await expect(queueItem).toBeVisible();

  await page.getByRole("button", { name: /consultant/i }).click();
  await page.getByRole("menuitemradio", { name: "Stakeholder" }).click();
  await page.keyboard.press("Escape");
  await expect(page.locator("[data-base-ui-inert]")).toHaveCount(0);

  await queueItem.getByRole("button", { name: "Approve" }).click();
  await expect(page.getByText(/O2C stream teleology approved\./)).toBeVisible();
  await expect(queueItem.getByText("approved", { exact: true })).toBeVisible();

  // Scene 6 — Exports + audit (demo script only by default)
  if (options.includeExports !== false) {
    await page.getByRole("link", { name: "Overview", exact: true }).click();
    await expect(page).toHaveURL(
      new RegExp(`/engagements/${engagementId ?? "eng-"}[^/]*$`),
    );
    await page.getByRole("button", { name: "Download PDF" }).click();
    await expect(page.getByText("PDF downloaded.")).toBeVisible({
      timeout: 30_000,
    });
    await page.getByRole("link", { name: "View audit trail" }).click();
    await expect(page).toHaveURL(/\/audit$/);
    await expect(page.locator("table tbody tr").first()).toBeVisible();
  }

  if (engagementId && options.keepEngagement !== true) {
    await request.delete(
      `${API}/api/v1/engagements/${engagementId}`,
    );
  }

  return engagementId;
}

/**
 * Consultant workshop: three notebooks at once after the spine is loaded.
 * Recording stays one cursor; this is the live parallel execution.
 */
export async function runParallelConsultantDiscovery(
  page: Page,
  context: BrowserContext,
  request: APIRequestContext,
  options: DemoFlowOptions = {},
): Promise<string | null> {
  const clientName = options.clientName ?? "Globex Telecom";
  const engagementName =
    options.engagementName ?? `Globex Digital Transformation ${Date.now()}`;

  await createEngagementViaUi(page, {
    name: engagementName,
    client: clientName,
  });
  const match = page.url().match(/\/engagements\/(eng-[a-f0-9]+)\//);
  const engagementId = match?.[1] ?? null;
  if (!engagementId) {
    throw new Error("Expected engagement id after create");
  }

  await loadO2cAndP2pBaselines(page);

  const processPage = await context.newPage();
  const ontologyPage = await context.newPage();
  const teleologyPage = await context.newPage();

  // Open three notebooks like a consultant desk, then work them together.
  await processPage.goto(`/engagements/${engagementId}/streams/o2c/process`);
  await expect(
    processPage.getByRole("heading", { name: /Process · Order to Cash/ }),
  ).toBeVisible({ timeout: 30_000 });

  await ontologyPage.goto(`/engagements/${engagementId}/streams/o2c/ontology`);
  await expect(ontologyPage.getByText("Thesaurus", { exact: true })).toBeVisible({
    timeout: 90_000,
  });

  await teleologyPage.goto(`/engagements/${engagementId}/teleology`);
  await expect(teleologyPage.getByText("Stream teleology")).toBeVisible({
    timeout: 30_000,
  });

  await Promise.all([
    discoverValueStream(processPage),
    discoverOntology(ontologyPage),
    discoverTeleology(teleologyPage),
  ]);

  await page.goto(`/engagements/${engagementId}/reality`);
  await expect(
    page.getByRole("heading", { name: "Reality ↔ Objectives" }),
  ).toBeVisible();
  await expect(page.getByText("Baseline", { exact: true })).toBeVisible();
  await expect(page.getByText("Enterprise reality", { exact: true })).toBeVisible();
  await expect(page.locator('[data-slot="ask-rail"]')).toBeVisible({
    timeout: 30_000,
  });

  await processPage.close();
  await ontologyPage.close();
  await teleologyPage.close();

  if (options.keepEngagement !== true) {
    await request.delete(
      `${API}/api/v1/engagements/${engagementId}`,
    );
  }

  return engagementId;
}
