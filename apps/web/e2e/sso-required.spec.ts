import { expect, test } from "@playwright/test";
import { createEngagement } from "./lib/api";
import { pickOption } from "./lib/demo-recording-flow";
import {
  getPasswordToken,
  isKeycloakUp,
  loginViaKeycloak,
  REQUIRED_API,
  REQUIRED_WEB,
} from "./lib/keycloak";

let keycloakAvailable = false;

test.beforeAll(async ({ request }) => {
  keycloakAvailable = await isKeycloakUp(request);
});

test.describe("SSO required API", () => {
  test("tokenless mutation -> 401", async ({ request }) => {
    test.skip(!keycloakAvailable, "Keycloak not running on :8081");

    const token = await getPasswordToken({ username: "alex", password: "alex" });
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
    test.skip(!keycloakAvailable, "Keycloak not running on :8081");

    const token = await getPasswordToken({ username: "alex", password: "alex" });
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
    test.skip(!keycloakAvailable, "Keycloak not running on :8081");

    await loginViaKeycloak(page, {
      username: "alex",
      password: "alex",
      expectHeaderName: /Alex Morgan/i,
    });

    const engagementName = `SSO Required ${Date.now()}`;
    const createResponsePromise = page.waitForResponse(
      (response) =>
        response.url() === `${REQUIRED_API}/api/v1/engagements` &&
        response.request().method() === "POST",
    );

    await expect(page).toHaveURL(`${REQUIRED_WEB}/engagements`);
    await page.getByRole("button", { name: "New engagement" }).click();
    await page.locator("#engagement-name").fill(engagementName);
    await page.locator("#engagement-client").fill("SSO Required Client");
    await page.locator("#engagement-industry").click();
    await pickOption(page, "Telecom (TM Forum eTOM)");
    await page.getByRole("button", { name: "Create and open streams" }).click();

    const createResponse = await createResponsePromise;
    const createBody = (await createResponse.json()) as { id: string };
    const createHeaders = await createResponse.request().allHeaders();

    expect(createResponse.ok()).toBeTruthy();
    expect(createHeaders.authorization).toMatch(/^Bearer\s+\S+/);
    await page.goto(`/engagements/${createBody.id}/streams`);
    await expect(page).toHaveURL(/\/engagements\/eng-[a-f0-9]+\/streams$/);
    await expect(
      page
        .locator('[data-slot="card"]')
        .filter({ hasText: "O2C · Order to Cash" }),
    ).toBeVisible();
  });

  test("unauthenticated engagements UI does not show mock list", async ({ page }) => {
    test.skip(!keycloakAvailable, "Keycloak not running on :8081");

    await page.goto("/engagements");
    await expect(
      page.getByRole("button", { name: /sign in with sso/i }),
    ).toBeVisible();
    await expect(page.getByText("Sign in to see engagements")).toBeVisible();
    await expect(page.getByText("Acme Corp")).toHaveCount(0);
    await expect(
      page.getByText("Digital transformation — Phase 1"),
    ).toHaveCount(0);
  });

  test("after SSO, engagements list is not mock Acme", async ({ page }) => {
    test.skip(!keycloakAvailable, "Keycloak not running on :8081");

    await loginViaKeycloak(page, {
      username: "alex",
      password: "alex",
      expectHeaderName: /Alex Morgan/i,
    });
    await expect(page.getByText("Acme Corp")).toHaveCount(0);
  });
});
