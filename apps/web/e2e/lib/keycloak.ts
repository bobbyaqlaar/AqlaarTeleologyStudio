import { expect, type APIRequestContext, type Page } from "@playwright/test";

import { endpoint } from "../../lib/config/endpoints";
import { SSO_CALLBACK, UI_SETTLE } from "../../lib/testing/budgets";

export const KEYCLOAK_ISSUER = endpoint("services.keycloak.issuer");
export const KEYCLOAK_CLIENT_ID = "ots-web";
export const REQUIRED_API = endpoint("profiles.e2eAuthRequired.api");
export const REQUIRED_WEB = endpoint("profiles.e2eAuthRequired.web");

/** The issuer as a URL matcher, built from the configured value rather than
 * repeated as a literal. */
const ISSUER_PATTERN = new RegExp(
  KEYCLOAK_ISSUER.replace(/^https?:\/\//, "").replace(
    /[.*+?^${}()|[\]\\]/g,
    "\\$&",
  ),
);

export async function isKeycloakUp(request: APIRequestContext): Promise<boolean> {
  try {
    const response = await request.get(
      `${KEYCLOAK_ISSUER}/.well-known/openid-configuration`,
    );
    return response.ok();
  } catch {
    return false;
  }
}

export async function getPasswordToken(opts: {
  username: string;
  password: string;
}): Promise<string> {
  const body = new URLSearchParams({
    grant_type: "password",
    client_id: KEYCLOAK_CLIENT_ID,
    username: opts.username,
    password: opts.password,
  });
  const response = await fetch(
    `${KEYCLOAK_ISSUER}/protocol/openid-connect/token`,
    {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body,
    },
  );
  if (!response.ok) {
    throw new Error(`token grant failed: ${response.status}`);
  }
  const json = (await response.json()) as { access_token: string };
  return json.access_token;
}

export async function loginViaKeycloak(
  page: Page,
  opts: { username: string; password: string; expectHeaderName: RegExp },
): Promise<void> {
  await page.goto("/engagements");
  const promptHeading = page.getByText("Sign in to see engagements");
  const roleButton = page.getByRole("button", { name: /consultant/i });
  // `isVisible()` does not wait. Asked straight after `goto`, it read "not drawn
  // yet" as "not there" and sent required mode after a role button it never
  // shows (PB-151). So wait until the page offers one way in, then choose.
  await expect(promptHeading.or(roleButton)).toBeVisible();
  if (await promptHeading.isVisible()) {
    await page.getByRole("button", { name: "Sign in with SSO" }).click();
  } else {
    await roleButton.click();
    await page.getByRole("menuitem", { name: "Sign in with SSO" }).click();
  }
  await expect(page).toHaveURL(ISSUER_PATTERN);
  await page.locator("#username").fill(opts.username);
  await page.locator("#password").fill(opts.password);
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page).toHaveURL(/\/auth\/callback/, {
    timeout: SSO_CALLBACK,
  });
  await expect(page).toHaveURL(/\/engagements/, { timeout: UI_SETTLE });
  await expect(page.getByRole("button", { name: opts.expectHeaderName })).toBeVisible();
}
