import { expect, test } from "@playwright/test";
import { createEngagement } from "./lib/api";
import { getPasswordToken, isKeycloakUp } from "./lib/keycloak";

const REQUIRED_API = "http://localhost:8001";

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
});
