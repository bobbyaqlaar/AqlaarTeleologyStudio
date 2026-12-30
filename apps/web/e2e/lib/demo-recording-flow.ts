import { readFile } from "node:fs/promises";

import { expect, test, type APIRequestContext, type BrowserContext, type Page } from "@playwright/test";

import { defaultIdentityForRole } from "../../lib/auth/session";
import { endpoint } from "../../lib/config/endpoints";
import {
  API_WRITE,
  BASELINE_LOAD,
  MODEL_STEP,
  MODEL_STEPS_IN_DEMO_FLOW,
  UI_SETTLE,
  describeMissingBudget,
  describeModelWait,
  testTimeoutFor,
} from "../../lib/testing/budgets";
import {
  addParticipant,
  deleteEngagement,
  demoIdentityHeaders,
} from "./api";

const API = endpoint("profiles.e2e.api");

/** Shared Playwright flow matching docs/DemoScript.md (create, load O2C+P2P,
 * process / ontology / teleology discovery, join, sign-off). */

export async function pickOption(
  page: Page,
  option: string | RegExp,
): Promise<void> {
  await page.getByRole("option", { name: option }).click();
}

/**
 * Walk the wizard the way a consultant does: its own Continue control.
 * `WizardFooter` renders a Button when the step owns `onContinue` (step 1) and
 * a Link when the shell supplies an href, so this accepts either. Labels come
 * from lib/constants/navigation.ts, which is the only place that declares them.
 */
export async function continueTo(page: Page, label: string): Promise<void> {
  const control = page
    .getByRole("button", { name: label })
    .or(page.getByRole("link", { name: label }));
  await expect(control).toBeVisible({ timeout: UI_SETTLE });
  await control.click();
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
  // The dialog's confirm button, read off components/engagements/
  // create-engagement-dialog.tsx:202. It said "Create and open streams" until
  // S14: that single stale name was what stopped seven of this suite's eight
  // specs, long before any of the selectors the plan's table lists.
  await page.getByRole("button", { name: "Create and open Step 1" }).click();
  await expect(page).toHaveURL(/\/engagements\/eng-[a-f0-9]+\/streams$/);
}

export interface DemoFlowOptions {
  clientName?: string;
  engagementName?: string;
  includeExports?: boolean;
  /** When true, skip DELETE so the engagement remains for inspection. */
  keepEngagement?: boolean;
}

/**
 * Step 1: confirm O2C and P2P are in scope on their native templates, and save.
 *
 * Renamed from `loadO2cAndP2pBaselines`, because nothing is loaded by hand any
 * more and a name that says otherwise is the defect this slice is about.
 * `components/scope/scope-directory-workspace.tsx:288` auto-loads the native
 * templates when the vertical is chosen, which engagement creation does — so
 * the step-1 matrix carries an include checkbox and a per-vertical radio
 * (`vertical-process-matrix.tsx:250,305`), and no load button at all. The
 * `button "Load baseline"` this used to click exists nowhere in the app: the
 * single grep hit is the status text "Load baseline first" in
 * `components/engagements/agent-schedule-panel.tsx:273`.
 */
export async function confirmO2cAndP2pScope(page: Page): Promise<void> {
  for (const stream of ["Order to Cash", "Procure to Pay"]) {
    const include = page.getByRole("checkbox", { name: `Include ${stream}` });
    await expect(include).toBeVisible({ timeout: UI_SETTLE });
    if (!(await include.isChecked())) {
      await include.check();
    }
    // The native cell for the engagement's own vertical, whichever that is.
    const native = page
      .getByRole("radio", { name: new RegExp(`^${stream} from .+ \\(native\\)$`) })
      .first();
    await expect(native).toBeVisible();
    if ((await native.getAttribute("aria-checked")) !== "true") {
      await native.click();
    }
    await expect(native).toHaveAttribute("aria-checked", "true");
  }

  // "Save Step 1" is rendered only when the form is dirty
  // (scope-directory-workspace.tsx:437). With the natives already loaded by the
  // vertical there is often nothing to save, and the footer saves anything
  // outstanding anyway — "Unsaved changes will also save automatically on
  // Continue" (:439), which is also why the footer's label switches to
  // "Save & Continue to Current Flow". So this saves when there is something to
  // save and asserts the banner then, rather than waiting for a control the
  // screen has no reason to show.
  const save = page.getByRole("button", { name: "Save Step 1" });
  if (await save.isVisible()) {
    await save.click();
    await expect(
      page.getByText("Scope and enterprise directory saved."),
    ).toBeVisible({ timeout: API_WRITE });
  }
}

/** Track A — value stream: tag a process step with function + system. */
export async function discoverValueStream(page: Page): Promise<void> {
  await page.getByRole("button", { name: "BPMN diagram" }).click();
  await expect(page.locator(".djs-container")).toBeVisible({ timeout: UI_SETTLE });
  // A step is not a button. bpmn-js renders each shape as
  // <g class="djs-element" data-element-id="…"> inside one SVG, which the
  // accessibility tree exposes as a single `img` carrying every label as text —
  // so `getByRole("button", { name: "Develop Sales Proposal" })` could never
  // match, whatever the name. The inspector says as much: "Select a process
  // step on the canvas to assign a function unit."
  //
  // The id is the baseline's own (data/baselines/telecom/o2c.bpmn:
  // <bpmn:task id="Task_etom_EARoot_EA5_EA1_EA2_EA7571" name="Develop Sales
  // Proposal" />) — the same fixture this step's name always came from, and
  // these specs create Telecom engagements.
  const step = page.locator(
    '.djs-element[data-element-id="Task_etom_EARoot_EA5_EA1_EA2_EA7571"]',
  );
  await expect(step).toBeVisible({ timeout: UI_SETTLE });
  await step.click();
  await expect(page.getByText("Selected step")).toBeVisible();

  await page.locator("#function-unit").click();
  await pickOption(page, "Sales");
  // The assignment shows on the control that made it, rather than on a canvas
  // label the SVG may or may not repaint. Matched case-insensitively on
  // purpose: the trigger renders the unit's **id** ("sales"), not the label
  // ("Sales") the option was picked by. That is a real nit of the same kind
  // PB-109 and the step-6 review found elsewhere, and it is declared in Pass 11
  // rather than hidden behind a loose matcher.
  await expect(page.locator("#function-unit")).toContainText(/sales/i);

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
  // components/ontology/ontology-workspace.tsx:594. "Loading ontology from
  // Fuseki…" has not been rendered since the step-3 design landed.
  await expect(page.getByText("Loading data model…")).toBeHidden({
    timeout: BASELINE_LOAD,
  });
  await expect(page.getByText("Thesaurus", { exact: true })).toBeVisible({
    timeout: UI_SETTLE,
  });
  await page.getByPlaceholder("Search concepts…").fill("order");
  const mapButton = page.getByRole("button", { name: "Map" }).first();
  await expect(mapButton).toBeVisible({ timeout: UI_SETTLE });
  await mapButton.click();
  // PB-128: this named NO budget and inherited the config's 15s, which is what
  // `demo-script` died on at 2.5m — the drafting agent was in flight, and
  // PB-125 measured an ordinary write at 6–12s under exactly that.
  await expect(
    page.getByText(/Mapped .+ to thesaurus concept\./),
  ).toBeVisible({ timeout: API_WRITE });
}

/** Track C — teleology: capture a goal and submit for review. */
export async function discoverTeleology(page: Page): Promise<void> {
  // The page's own heading (app/engagements/[id]/teleology/page.tsx:47).
  // "Stream teleology" is rendered nowhere.
  await expect(
    page.getByRole("heading", { name: "Target State" }),
  ).toBeVisible({ timeout: UI_SETTLE });

  // Pick the stream explicitly. The editor opens on whichever row it defaults
  // to — a run that typed straight into it put the objective on **c2m** while
  // the Reality page reads o2c, which is exactly the kind of silent mismatch
  // this suite exists to catch. The chip is a plain button labelled with the
  // stream's shortLabel (components/streams/stream-chip-bar.tsx:51-58).
  await page.getByRole("button", { name: "O2C", exact: true }).click();

  // An objective, through the editor's own controls: components/teleology/
  // objectives-editor.tsx. There is no "Add goal…" placeholder and no
  // "Save row" button; the row editor's save is "Save outcomes"
  // (teleology-row-editor.tsx:187) and its banner is "Target outcomes saved."
  // (teleology-workspace.tsx:187).
  await page.getByRole("button", { name: "Add objective" }).click();
  const statement = page
    .getByPlaceholder("What outcome are we targeting?")
    .last();
  await statement.fill("Cut order cycle time by 30%");
  await expect(statement).toHaveValue("Cut order cycle time by 30%");

  await page.getByRole("button", { name: "Save outcomes" }).click();
  await expect(page.getByText("Target outcomes saved.")).toBeVisible({
    timeout: API_WRITE,
  });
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
  // PB-128: this flow takes MODEL_STEPS_IN_DEMO_FLOW model steps, each allowed
  // MODEL_STEP. A caller whose own timeout cannot cover that would die INSIDE
  // a model call, at a point that looks like a product defect — which is how a
  // previous session came to diagnose one. Fail now, and say what to add.
  const needed = testTimeoutFor(MODEL_STEPS_IN_DEMO_FLOW);
  const available = test.info().timeout;
  expect(
    available,
    describeMissingBudget(available, needed),
  ).toBeGreaterThanOrEqual(needed);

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

  // Scene 3 — Open the spine (confirm O2C + P2P in scope)
  await confirmO2cAndP2pScope(page);

  // The step-1 footer is how a consultant leaves step 1: its handleContinue
  // pushes /streams/<first enabled>/process (scope-directory-workspace.tsx:303-320).
  // The card-level "Edit process" button this used to click lives only on the
  // stream page, never on the step-1 matrix.
  await continueTo(page, "Continue to Current Flow");
  await expect(page).toHaveURL(/\/streams\/o2c\/process$/);

  // Scene 4 Track A — Value stream (process tagging; BPMN tab)
  await discoverValueStream(page);

  // Scene 4 Track B — Ontology + thesaurus. There is no "Ontology" link in the
  // shell; the wizard's step 2 continues to the data model.
  await continueTo(page, "Continue to Data Model");
  await expect(page).toHaveURL(/\/ontology$/);
  await discoverOntology(page);

  // Scene 4 Track C — Teleology. The header link "Continue to teleology" was
  // removed by the step-3 design; the footer label is the step's own
  // (lib/constants/navigation.ts:56).
  await continueTo(page, "Continue to Target State");
  await expect(page).toHaveURL(/\/teleology$/);
  await discoverTeleology(page);

  // Scene 5 — Put the three together. "Reality ↔ Objectives" is neither a link
  // nor a heading: the only place that string is rendered is the loading line
  // "Loading Reality ↔ Objectives…" (reality-workspace.tsx:217). The route is
  // reached from Gap Analysis through the S6 link (alignment-workspace.tsx:292-300),
  // and the page's heading is "Reality ↔ Target" (reality/page.tsx:46).
  await continueTo(page, "Continue to Gap Analysis");
  await expect(page).toHaveURL(/\/alignment$/);
  await page
    .getByRole("link", { name: "Compare against the loaded baseline" })
    .click();
  await expect(page).toHaveURL(/\/reality$/);
  await expect(
    page.getByRole("heading", { name: "Reality ↔ Target" }),
  ).toBeVisible({ timeout: UI_SETTLE });
  await expect(page.getByText("Baseline", { exact: true })).toBeVisible();
  await expect(page.getByText("Enterprise reality", { exact: true })).toBeVisible();
  await expect(page.locator('[data-slot="ask-rail"]')).toBeVisible({
    timeout: UI_SETTLE,
  });

  // Scene 5 — Workshop (facilitator join of the three tracks). The header's
  // presenter entry is named by its aria-label, "Present this engagement"
  // (app-header.tsx:91); its visible text is just "Present", and no
  // "Workshop mode" link exists.
  await page.getByRole("link", { name: "Present this engagement" }).click();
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

  // Scene 6 — Gap Analysis + bridge gaps. Exit from the presenter lands on the
  // engagement overview, which renders the seven steps as plain list items and
  // offers exactly one way back in: "Start Step 1: Scope & Directory". There is
  // no stepper there, so this re-enters the wizard the way the screen affords
  // and then takes the stepper chip, which only exists inside the wizard.
  await page
    .getByRole("link", { name: "Start Step 1: Scope & Directory" })
    .click();
  await expect(page).toHaveURL(/\/streams$/);

  // The step is called "Gap Analysis" (lib/constants/navigation.ts:72); no
  // "Alignment" link is rendered. A complete chip is named "<ShortLabel>,
  // complete for every loaded stream in scope"
  // (lib/scope/step-complete-label.ts:17) and an incomplete one carries its
  // number, so the name is matched as a substring rather than exactly.
  await page.getByRole("link", { name: /Gap Analysis/ }).first().click();
  await expect(page).toHaveURL(/\/alignment$/);
  // Pick the stream, as discoverTeleology does. This page opens on the first
  // loaded one (C2M), the objective was saved on O2C, and the button is disabled
  // for a stream with no goal. Playwright then waited out the whole test
  // timeout on a click that could not land.
  await page.getByRole("button", { name: "O2C", exact: true }).click();
  const bridgeGaps = page.getByRole("button", { name: "Bridge gaps with AI" });
  await expect(bridgeGaps).toBeEnabled({ timeout: UI_SETTLE });
  await bridgeGaps.click();
  // PB-129: "(stub)" is part of the assertion. Playwright reuses an API already
  // listening on this port, and that one may be a dev server on a real model.
  await expect(
    page.getByText(/AI drafted [1-9]\d* solution option\(s\) \(stub\)/),
    describeModelWait("solution options", MODEL_STEP),
  ).toBeVisible({ timeout: MODEL_STEP });

  // Scene 6 — Initiatives, through the wizard's own Continue.
  await continueTo(page, "Continue to Initiatives");
  await expect(page).toHaveURL(/\/initiatives$/);
  await page.getByRole("button", { name: "Draft initiatives with AI" }).click();
  await expect(
    page.getByText(/AI drafted [1-9]\d* initiative candidate\(s\) \(heuristic\+stub\)/),
    describeModelWait("initiative candidates", MODEL_STEP),
  ).toBeVisible({ timeout: MODEL_STEP });

  // Scene 6 — Stakeholder approval.
  await continueTo(page, "Continue to Sign-Off");
  await expect(page).toHaveURL(/\/handoff$/);
  // Exactly these two, by name (PB-142). Scope and Initiatives need no
  // per-stream coverage. Current Flow, Data Model, Target State and Gap
  // Analysis tick only when EVERY loaded stream is covered: creation loads five
  // and this journey covers O2C alone, so a tick on one of them would claim
  // work nobody did. Review ticks when every loaded stream is approved.
  await expect(
    page
      .locator('ol[aria-label="Engagement progress"] > li')
      .filter({ has: page.locator("svg.lucide-check") }),
  ).toHaveText(["Scope", "Initiatives"]);

  const queueItem = page
    .locator("tr")
    .filter({ hasText: "O2C stream teleology" });
  await expect(queueItem).toBeVisible();

  // The client's stakeholder joins the engagement. Without this the approval
  // answers 404: creation adds only the consultant (PB-047).
  if (!engagementId) {
    throw new Error("Expected engagement id after create");
  }
  const stakeholder = defaultIdentityForRole("stakeholder");
  await addParticipant(request, {
    apiBase: API,
    headers: demoIdentityHeaders("consultant"),
    engagementId,
    participant: {
      userId: stakeholder.id,
      displayName: stakeholder.name,
      role: "stakeholder",
      functionUnits: ["sales"],
    },
  });

  await page.getByRole("button", { name: /consultant/i }).click();
  await page.getByRole("menuitemradio", { name: "Stakeholder" }).click();
  await page.keyboard.press("Escape");
  await expect(page.locator("[data-base-ui-inert]")).toHaveCount(0);

  await queueItem.getByRole("button", { name: "Approve" }).click();
  await expect(page.getByText(/O2C stream teleology approved\./)).toBeVisible();
  await expect(queueItem.getByText("approved", { exact: true })).toBeVisible();

  // Scene 6 — Exports + audit (demo script only by default)
  if (options.includeExports !== false) {
    // Moved from Overview to Settings, which is the only route that renders
    // EngagementExportsCard (settings-governance-workspace.tsx:83). Both
    // controls are real; the route the assertions used was not. Reached by the
    // header's own entry (app-header.tsx:104-106).
    await page
      .getByRole("link", { name: "Engagement settings and governance" })
      .click();
    await expect(page).toHaveURL(/\/settings$/);
    // The file, not only the banner that reports it.
    const [download] = await Promise.all([
      page.waitForEvent("download", { timeout: API_WRITE }),
      page.getByRole("button", { name: "Download PDF" }).click(),
    ]);
    const pdf = await readFile(await download.path());
    expect(pdf.subarray(0, 5).toString("latin1")).toBe("%PDF-");
    await expect(page.getByText("PDF downloaded.")).toBeVisible({
      timeout: API_WRITE,
    });
    await page.getByRole("link", { name: "View audit trail" }).click();
    await expect(page).toHaveURL(/\/audit$/);
    // The approval itself, by the person who gave it. Any row at all is not
    // evidence: creating the engagement writes one (PB-142).
    await expect(
      page
        .locator("table tbody tr")
        .filter({ hasText: "teleology · status changed" })
        .filter({ hasText: "to: approved" }),
    ).toContainText(stakeholder.name);
  }

  if (options.keepEngagement !== true) {
    await deleteEngagement(request, {
      apiBase: API,
      headers: demoIdentityHeaders("consultant"),
      engagementId,
    });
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

  await confirmO2cAndP2pScope(page);

  const processPage = await context.newPage();
  const ontologyPage = await context.newPage();
  const teleologyPage = await context.newPage();

  // Open three notebooks like a consultant desk, then work them together.
  // These three `goto`s are deliberate and are the point of this spec: it
  // exists to prove three tabs can be worked in parallel, which is a
  // direct-URL entry by definition — a consultant opens them from an existing
  // engagement. The journey-by-clicking case is demo-script.spec.ts, through
  // runDemoRecordingFlow. Everything downstream of these three is reached by
  // clicking.
  await processPage.goto(`/engagements/${engagementId}/streams/o2c/process`);
  // The step-2 page is titled "Current Flow · <stream>"
  // (app/engagements/[id]/streams/[streamId]/process/page.tsx), matching the
  // wizard's own name for the step. "Process · Order to Cash" is rendered
  // nowhere — another stale string this slice's table does not list.
  await expect(
    processPage.getByRole("heading", { name: /Current Flow · Order to Cash/ }),
  ).toBeVisible({ timeout: UI_SETTLE });

  await ontologyPage.goto(`/engagements/${engagementId}/streams/o2c/ontology`);
  await expect(ontologyPage.getByText("Thesaurus", { exact: true })).toBeVisible({
    timeout: BASELINE_LOAD,
  });

  await teleologyPage.goto(`/engagements/${engagementId}/teleology`);
  await expect(
    teleologyPage.getByRole("heading", { name: "Target State" }),
  ).toBeVisible({ timeout: UI_SETTLE });

  await Promise.all([
    discoverValueStream(processPage),
    discoverOntology(ontologyPage),
    discoverTeleology(teleologyPage),
  ]);

  // Was a `goto` into /reality, which is exactly what F11 says hides defects:
  // `page` is already in the chrome on this engagement, so it walks there.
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
  await expect(page.getByText("Baseline", { exact: true })).toBeVisible();
  await expect(page.getByText("Enterprise reality", { exact: true })).toBeVisible();
  await expect(page.locator('[data-slot="ask-rail"]')).toBeVisible({
    timeout: UI_SETTLE,
  });

  await processPage.close();
  await ontologyPage.close();
  await teleologyPage.close();

  if (options.keepEngagement !== true) {
    await deleteEngagement(request, {
      apiBase: API,
      headers: demoIdentityHeaders("consultant"),
      engagementId,
    });
  }

  return engagementId;
}
