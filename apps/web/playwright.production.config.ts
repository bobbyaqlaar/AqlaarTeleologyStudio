import { defineConfig, devices } from "@playwright/test";
import { endpoint, portOf } from "./lib/config/endpoints";
import { UI_SETTLE, testTimeoutFor } from "./lib/testing/budgets";

const WEB = endpoint("profiles.e2eProduction.web");

/**
 * PB-152: what a visitor gets from a PRODUCTION build when the API refuses or
 * fails. Next.js hides a server component's error from the browser only in
 * production, so no test on `next dev` can see these screens.
 *
 * `npm run test:e2e:production`. It needs no database, Fuseki or Keycloak: the
 * spec runs its own API on `profiles.e2eProduction.api`.
 */
export default defineConfig({
  testDir: "./e2e",
  testMatch: /production-errors\.spec\.ts/,
  timeout: testTimeoutFor(0),
  expect: { timeout: UI_SETTLE },
  // One API stands behind every test here, and one test takes it away.
  workers: 1,
  fullyParallel: false,
  retries: 0,
  reporter: [["list"]],
  use: { ...devices["Desktop Chrome"], baseURL: WEB, trace: "retain-on-failure" },
  webServer: {
    command: `npm run build && npm run start -- -p ${portOf("profiles.e2eProduction.web")}`,
    url: WEB,
    env: {
      // Both are fixed into the bundle when it is built, not when it starts.
      NEXT_PUBLIC_OTS_API_URL: endpoint("profiles.e2eProduction.api"),
      NEXT_PUBLIC_OTS_AUTH_MODE: "required",
      OTS_NEXT_DIST_DIR: ".next-production",
    },
    // Never reuse: a server left running would be testing an older build.
    reuseExistingServer: false,
    timeout: 240_000,
  },
});
