import { test } from "@playwright/test";
import { isKeycloakUp, loginViaKeycloak } from "./lib/keycloak";
import { requiredSecret } from "../lib/config/credentials";

let keycloakAvailable = false;

test.beforeAll(async ({ request }) => {
  keycloakAvailable = await isKeycloakUp(request);
});

/**
 * OIDC PKCE login against the dev Keycloak realm (infra/keycloak/ots-realm.json).
 * Requires `docker compose up -d keycloak` on port 8081.
 */
test("SSO: consultant signs in via Keycloak and session shows in header", async ({
  page,
}) => {
  test.skip(!keycloakAvailable, "Keycloak not running on :8081");

  await loginViaKeycloak(page, {
    username: "alex",
    password: requiredSecret("OTS_E2E_SSO_PASSWORD_ALEX"),
    expectHeaderName: /Alex Morgan/i,
  });
});

test("SSO: stakeholder signs in and role is stakeholder", async ({ page }) => {
  test.skip(!keycloakAvailable, "Keycloak not running on :8081");

  await loginViaKeycloak(page, {
    username: "jordan",
    password: requiredSecret("OTS_E2E_SSO_PASSWORD_JORDAN"),
    expectHeaderName: /Jordan Lee/i,
  });
});
