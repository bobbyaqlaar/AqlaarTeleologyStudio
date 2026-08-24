import { expect, type APIRequestContext, type Page } from "@playwright/test";

export const KEYCLOAK_ISSUER = "http://localhost:8081/realms/ots";
export const KEYCLOAK_CLIENT_ID = "ots-web";
export const REQUIRED_API = "http://localhost:8001";
export const REQUIRED_WEB = "http://localhost:3101";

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
  if (await promptHeading.isVisible().catch(() => false)) {
    await page.getByRole("button", { name: "Sign in with SSO" }).click();
  } else {
    await page.getByRole("button", { name: /consultant/i }).click();
    await page.getByRole("menuitem", { name: "Sign in with SSO" }).click();
  }
  await expect(page).toHaveURL(/localhost:8081\/realms\/ots/);
  await page.locator("#username").fill(opts.username);
  await page.locator("#password").fill(opts.password);
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page).toHaveURL(/\/auth\/callback/, { timeout: 15_000 });
  await expect(page).toHaveURL(/\/engagements/, { timeout: 30_000 });
  await expect(page.getByRole("button", { name: opts.expectHeaderName })).toBeVisible();
}
