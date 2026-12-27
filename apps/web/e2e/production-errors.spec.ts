import { createServer, type Server } from "node:http";
import { expect, test, type Page } from "@playwright/test";
import { endpoint, portOf } from "../lib/config/endpoints";

/**
 * PB-152. Runs on `next build` + `next start` through
 * `playwright.production.config.ts`, never on the dev server.
 *
 * The API here is this file's own: it answers `/engagements/eng-<status>` with
 * that status, so each case is one address.
 */
const API_PORT = portOf("profiles.e2eProduction.api");
const WEB = endpoint("profiles.e2eProduction.web");

const HEALTHY = {
  id: "eng-200",
  name: "Production build",
  client: "Zenith Tech",
  industry: "generic",
  status: "active",
  createdAt: "2026-12-27T00:00:00Z",
  updatedAt: "2026-12-27T00:00:00Z",
  participants: [],
  functionUnits: [],
  valueStreams: [],
};

/** A 200 whose body breaks the page: a crash in our render, not in the API. */
const BREAKS_THE_PAGE = { ...HEALTHY, id: "eng-crash", valueStreams: null };

const LOADS: Record<string, object> = {
  "/api/v1/engagements": [{ ...HEALTHY, id: "eng-403" }],
  "/api/v1/engagements/eng-200": HEALTHY,
  "/api/v1/engagements/eng-crash": BREAKS_THE_PAGE,
};

function startApi(): Promise<Server> {
  const server = createServer((request, response) => {
    const path = new URL(request.url ?? "/", "http://api.invalid").pathname;
    const refused = /^\/api\/v1\/engagements\/eng-([45]\d\d)(\/|$)/.exec(path)?.[1];
    // Anything this file does not mean to answer is a 404, never a wrong body.
    const status = refused ? Number(refused) : path in LOADS ? 200 : 404;
    response.writeHead(request.method === "OPTIONS" ? 204 : status, {
      "Content-Type": "application/json",
      "Access-Control-Allow-Origin": WEB,
      "Access-Control-Allow-Headers": "*",
    });
    response.end(
      request.method === "OPTIONS"
        ? undefined
        : JSON.stringify(LOADS[path] ?? { detail: `fake ${status}` }),
    );
  });
  return new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(API_PORT, () => resolve(server));
  });
}

function stopApi(server: Server): Promise<void> {
  return new Promise((resolve, reject) => {
    server.close((error) => (error ? reject(error) : resolve()));
    server.closeAllConnections();
  });
}

let api: Server | null = null;

test.beforeEach(async () => {
  api = await startApi();
});

test.afterEach(async () => {
  if (api) {
    await stopApi(api);
    api = null;
  }
});

/** Opens the address as a visitor would, and returns the page's own status. */
async function open(page: Page, path: string): Promise<number> {
  const response = await page.goto(path);
  if (!response) {
    throw new Error(`no response for ${path}`);
  }
  return response.status();
}

async function expectNotBlamedOnTheApp(page: Page): Promise<void> {
  await expect(page.getByText("This screen failed to render")).toHaveCount(0);
}

for (const path of ["", "/workshop", "/streams", "/streams/o2c/process-model"]) {
  test(`signed out on a direct link: 401 and a way in (${path || "/"})`, async ({
    page,
  }) => {
    expect(await open(page, `/engagements/eng-401${path}`)).toBe(401);
    await expect(page.getByText("Sign in required")).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Sign in with SSO" }),
    ).toBeVisible();
    await expectNotBlamedOnTheApp(page);
  });
}

test("no access: 403, and it says so", async ({ page }) => {
  expect(await open(page, "/engagements/eng-403/workshop")).toBe(403);
  await expect(page.getByText("You cannot see this")).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Back to engagements" }),
  ).toBeVisible();
  await expectNotBlamedOnTheApp(page);
});

test("no access after a click inside the app says the same", async ({ page }) => {
  await open(page, "/engagements");
  await page.locator('a[href="/engagements/eng-403"]').first().click();
  await expect(page.getByText("You cannot see this")).toBeVisible();
  await expectNotBlamedOnTheApp(page);
});

test("no such engagement: 404 and the not-found page", async ({ page }) => {
  expect(await open(page, "/engagements/eng-404/workshop")).toBe(404);
  await expect(page.getByText("Page not found")).toBeVisible();
});

test("the API fails: 500, and the service is named", async ({ page }) => {
  expect(await open(page, "/engagements/eng-503/workshop")).toBe(500);
  await expect(page.getByText("Could not load engagement")).toBeVisible();
  await expect(page.getByText("The API did not return this view.")).toBeVisible();
  await expectNotBlamedOnTheApp(page);
});

test("the API is not running, and Try again works once it is", async ({ page }) => {
  if (api) {
    await stopApi(api);
    api = null;
  }
  expect(await open(page, "/engagements/eng-200/streams")).toBe(500);
  await expect(page.getByText("Could not load engagement")).toBeVisible();
  await expectNotBlamedOnTheApp(page);

  api = await startApi();
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByText("Could not load engagement")).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Zenith Tech" }).first()).toBeVisible();
});

test("our own render crash is still called that", async ({ page }) => {
  expect(await open(page, "/engagements/eng-crash/streams")).toBe(500);
  await expect(page.getByText("This screen failed to render")).toBeVisible();
  await expect(page.getByText("Could not load engagement")).toHaveCount(0);
});
