import { expect, test } from "@playwright/test";
import { createEngagement, deleteEngagement } from "./lib/api";
import { requiredSecret } from "../lib/config/credentials";
import { API_WRITE } from "../lib/testing/budgets";
import { createEngagementViaUi } from "./lib/demo-recording-flow";
import {
  getPasswordToken,
  isKeycloakUp,
  loginViaKeycloak,
  REQUIRED_API,
  REQUIRED_WEB,
} from "./lib/keycloak";

test.beforeAll(async ({ request }) => {
  const keycloakAvailable = await isKeycloakUp(request);
  if (!keycloakAvailable) {
    throw new Error(
      "Keycloak not running on :8081 — sso-required is fail-closed",
    );
  }
});

test.describe("SSO required API", () => {
  test("tokenless mutation -> 401", async ({ request }) => {
    const token = await getPasswordToken({
      username: "alex",
      password: requiredSecret("OTS_E2E_SSO_PASSWORD_ALEX"),
    });
    const engagementId = await createEngagement(request, {
      apiBase: REQUIRED_API,
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
      },
    });
    const response = await request.patch(
      `${REQUIRED_API}/api/v1/engagements/${engagementId}/streams/o2c/approval`,
      {
        headers: { "Content-Type": "application/json" },
        data: { approvalStatus: "in_review" },
      },
    );

    expect(response.status()).toBe(401);
    expect(response.headers()["www-authenticate"]).toBeTruthy();
  });

  test("alex bearer mutation -> 200", async ({ request }) => {
    const token = await getPasswordToken({
      username: "alex",
      password: requiredSecret("OTS_E2E_SSO_PASSWORD_ALEX"),
    });
    const authHeaders = {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
    };
    const engagementId = await createEngagement(request, {
      apiBase: REQUIRED_API,
      headers: authHeaders,
    });

    const loadBaselineResponse = await request.post(
      `${REQUIRED_API}/api/v1/engagements/${engagementId}/streams/o2c/load-baseline`,
      { headers: authHeaders },
    );
    expect(loadBaselineResponse.ok()).toBeTruthy();
    const response = await request.patch(
      `${REQUIRED_API}/api/v1/engagements/${engagementId}/streams/o2c/approval`,
      {
        headers: authHeaders,
        data: { approvalStatus: "in_review" },
      },
    );

    expect(response.status()).toBe(200);
  });

  test("SSO UI: alex signs in and mutation succeeds against required API", async ({
    page,
  }) => {
    await loginViaKeycloak(page, {
      username: "alex",
      password: requiredSecret("OTS_E2E_SSO_PASSWORD_ALEX"),
      expectHeaderName: /Alex Morgan/i,
    });

    const engagementName = `SSO Required ${Date.now()}`;
    const createResponsePromise = page.waitForResponse(
      (response) =>
        response.url() === `${REQUIRED_API}/api/v1/engagements` &&
        response.request().method() === "POST",
    );

    await expect(page).toHaveURL(`${REQUIRED_WEB}/engagements`);
    await createEngagementViaUi(page, {
      skipGoto: true,
      name: engagementName,
      client: "SSO Required Client",
      industry: "Telecom (TM Forum eTOM)",
    });

    const createResponse = await createResponsePromise;
    const createHeaders = await createResponse.request().allHeaders();

    expect(createResponse.ok()).toBeTruthy();
    expect(createHeaders.authorization).toMatch(/^Bearer\s+\S+/);
    await expect(page).toHaveURL(/\/engagements\/eng-[a-f0-9]+\/streams$/);
    await expect(
      page
        .locator('[data-slot="card"]')
        .filter({ hasText: "O2C · Order to Cash" }),
    ).toBeVisible();
  });

  test("SSO UI: alex finds jordan by name, and jordan gets in", async ({
    page,
    browser,
    request,
  }) => {
    const headers = {
      Authorization: `Bearer ${await getPasswordToken({
        username: "alex",
        password: requiredSecret("OTS_E2E_SSO_PASSWORD_ALEX"),
      })}`,
    };
    const engagementId = await createEngagement(request, {
      apiBase: REQUIRED_API,
      headers,
      name: `SSO People ${Date.now()}`,
    });
    const url = `${REQUIRED_WEB}/engagements/${engagementId}`;

    const jordan = await browser.newContext({ baseURL: REQUIRED_WEB });
    const theirs = await jordan.newPage();
    await loginViaKeycloak(theirs, {
      username: "jordan",
      password: requiredSecret("OTS_E2E_SSO_PASSWORD_JORDAN"),
      expectHeaderName: /Jordan Lee/i,
    });
    await expect(theirs.getByText(/^\d+ engagements?$/)).toBeVisible();
    await expect(
      theirs.getByRole("button", { name: "New engagement" }),
    ).toHaveCount(0);
    expect((await theirs.goto(url))?.status()).toBe(404);

    await loginViaKeycloak(page, {
      username: "alex",
      password: requiredSecret("OTS_E2E_SSO_PASSWORD_ALEX"),
      expectHeaderName: /Alex Morgan/i,
    });
    await page.goto(`${url}/people`);
    await page.getByRole("button", { name: "Add person" }).click();
    await page.getByLabel("Find a person").fill("jordan");
    await page
      .getByRole("radio", { name: /^Jordan Lee \(jordan\) · signs in as stakeholder/ })
      .check();
    await expect(page.getByLabel("Name on this engagement")).toHaveValue(
      "Jordan Lee",
    );
    await expect(page.getByRole("radio", { name: /^Consultant/ })).toBeDisabled();
    await page.getByRole("button", { name: "Add to engagement" }).click();
    await expect(page.getByText("Jordan Lee was added.")).toBeVisible({
      timeout: API_WRITE,
    });

    expect((await theirs.goto(`${url}/people`))?.status()).toBe(200);
    await expect(theirs.getByText("(you)")).toBeVisible();
    await expect(
      theirs.getByRole("button", { name: "Add person" }),
    ).toHaveCount(0);
    await jordan.close();
    await deleteEngagement(request, {
      apiBase: REQUIRED_API,
      headers,
      engagementId,
    });
  });

  test("unauthenticated engagements UI shows SSO chrome only", async ({ page }) => {
    await page.goto("/engagements");
    await expect(
      page.getByRole("button", { name: /sign in with sso/i }),
    ).toBeVisible();
    await expect(page.getByText("Sign in to see engagements")).toBeVisible();
    await expect(page.getByRole("button", { name: "New engagement" })).toHaveCount(
      0,
    );
    await expect(page.getByText("No engagements yet")).toHaveCount(0);
  });

  test("after SSO, engagements list shows a unique created client", async ({
    page,
  }) => {
    await loginViaKeycloak(page, {
      username: "alex",
      password: requiredSecret("OTS_E2E_SSO_PASSWORD_ALEX"),
      expectHeaderName: /Alex Morgan/i,
    });
    await expect(page.getByText("Sign in to see engagements")).toHaveCount(0);
    await expect(page.getByRole("button", { name: "New engagement" })).toBeVisible();

    // The card shows both, so neither may contain the other.
    const stamp = Date.now();
    const uniqueClient = `Signal client ${stamp}`;
    await createEngagementViaUi(page, {
      skipGoto: true,
      name: `Signal engagement ${stamp}`,
      client: uniqueClient,
      industry: "Telecom (TM Forum eTOM)",
    });
    await page.goto("/engagements");
    await expect(page.getByText(uniqueClient)).toBeVisible();
  });

  test("after SSO, POST /api/auth/refresh returns 200", async ({ page }) => {
    await loginViaKeycloak(page, {
      username: "alex",
      password: requiredSecret("OTS_E2E_SSO_PASSWORD_ALEX"),
      expectHeaderName: /Alex Morgan/i,
    });
    const refreshResponse = await page.request.post("/api/auth/refresh");
    expect(refreshResponse.status()).toBe(200);
    const body = (await refreshResponse.json()) as { access_token?: string };
    expect(body.access_token).toBeTruthy();
    await expect(page.getByText(/Alex Morgan/i)).toBeVisible();
  });

  test("unauthenticated deep link shows required-mode SSO prompt", async ({
    page,
    request,
  }) => {
    const token = await getPasswordToken({
      username: "alex",
      password: requiredSecret("OTS_E2E_SSO_PASSWORD_ALEX"),
    });
    const engagementId = await createEngagement(request, {
      apiBase: REQUIRED_API,
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
      },
    });

    // Direct URL on purpose: the deep link is what is under test. It is answered
    // by app/engagements/[id]/unauthorized.tsx, whose title is not the list's.
    const response = await page.goto(
      `${REQUIRED_WEB}/engagements/${engagementId}/streams`,
    );
    expect(response?.status()).toBe(401);

    await expect(page.getByText("Sign in required")).toBeVisible();
    await expect(page.getByText("This workspace requires SSO.")).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Sign in with SSO" }),
    ).toBeVisible();
  });
});
