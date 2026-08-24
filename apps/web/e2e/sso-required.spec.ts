import { expect, test } from "@playwright/test";
import { createEngagement } from "./lib/api";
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

    await request.post(
      `${REQUIRED_API}/api/v1/engagements/${engagementId}/streams/o2c/load-baseline`,
      { headers: authHeaders },
    );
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
    await page.getByRole("option", { name: "Telecom (TM Forum eTOM)" }).click();
    // Selector path: "New engagement" -> #engagement-name/#engagement-client/#engagement-industry -> "Create and open streams".
    await page.getByRole("button", { name: "Create and open streams" }).click();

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
});
