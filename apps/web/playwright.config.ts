import { defineConfig, devices } from "@playwright/test";
import { endpoint, portOf } from "./lib/config/endpoints";
import {
  KEYCLOAK_ISSUER,
  REQUIRED_API,
  REQUIRED_WEB,
} from "./e2e/lib/keycloak";

const WEB = endpoint("profiles.e2e.web");
const API = endpoint("profiles.e2e.api");

/**
 * E2E for the consultant flow against the real stack.
 *
 * Prerequisites: `docker compose up -d postgres fuseki` from the repo root
 * (the API webServer below needs both). Project `sso-required` **fails** if
 * Keycloak is not up (fail-closed) — its issuer, like every port and URL here,
 * comes from `apps/web/config/endpoints.json` (PB-118), never from a literal.
 *
 * All four webServer entries start whichever project is selected, and the
 * readiness rule treats a 404 as "absent", so a foreign process on one of
 * these ports aborts the whole run. That is why the ports are configurable.
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 300_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: WEB,
    trace: "retain-on-failure",
  },
  projects: [
    {
      name: "chromium",
      testIgnore: /sso-required\.spec\.ts/,
      use: { ...devices["Desktop Chrome"] },
    },
    {
      name: "sso-required",
      testMatch: /sso-required\.spec\.ts/,
      use: { ...devices["Desktop Chrome"], baseURL: REQUIRED_WEB },
    },
  ],
  webServer: [
    {
      command: `npm run dev -- -p ${portOf("profiles.e2e.web")}`,
      url: WEB,
      reuseExistingServer: true,
      timeout: 120_000,
    },
    {
      command:
        'cd ../.. && uv run --with fastapi --with "uvicorn[standard]" --with sqlmodel ' +
        '--with "psycopg[binary]" --with anthropic --with python-dotenv ' +
        '--with httpx --with alembic --with reportlab --with "pyjwt[crypto]" ' +
        `python -m uvicorn main:app --app-dir services/api --port ${portOf(
          "profiles.e2e.api",
        )}`,
      cwd: ".",
      env: {
        // One string that is both an endpoint and a credential, so it moves
        // with the credentials in PB-119, not here.
        OTS_DATABASE_URL: "postgresql+psycopg://ots:ots@localhost:5434/ots",
        FUSEKI_URL: endpoint("services.fuseki.url"),
        FUSEKI_DATASET: endpoint("services.fuseki.dataset"),
        FUSEKI_USER: "admin",
        FUSEKI_PASSWORD: "admin",
        OTS_BASELINE_DIR: "data/baselines",
        OTS_THESAURUS_DIR: "data/thesaurus",
      },
      url: `${API}/api/v1/engagements`,
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
    {
      command:
        'cd ../.. && uv run --with fastapi --with "uvicorn[standard]" --with sqlmodel ' +
        '--with "psycopg[binary]" --with anthropic --with python-dotenv ' +
        '--with httpx --with alembic --with reportlab --with "pyjwt[crypto]" ' +
        `python -m uvicorn main:app --app-dir services/api --port ${portOf(
          "profiles.e2eAuthRequired.api",
        )}`,
      cwd: ".",
      env: {
        // One string that is both an endpoint and a credential, so it moves
        // with the credentials in PB-119, not here.
        OTS_DATABASE_URL: "postgresql+psycopg://ots:ots@localhost:5434/ots",
        OTS_AUTH_MODE: "required",
        OTS_OIDC_ISSUER: KEYCLOAK_ISSUER,
        FUSEKI_URL: endpoint("services.fuseki.url"),
        FUSEKI_DATASET: endpoint("services.fuseki.dataset"),
        FUSEKI_USER: "admin",
        FUSEKI_PASSWORD: "admin",
        OTS_BASELINE_DIR: "data/baselines",
        OTS_THESAURUS_DIR: "data/thesaurus",
      },
      url: `${REQUIRED_API}/api/v1/engagements`,
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
    {
      command: `npm run dev -- -p ${portOf("profiles.e2eAuthRequired.web")}`,
      url: REQUIRED_WEB,
      env: {
        NEXT_PUBLIC_OTS_API_URL: REQUIRED_API,
        NEXT_PUBLIC_OTS_AUTH_MODE: "required",
        OTS_NEXT_DIST_DIR: ".next-sso-required",
      },
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
  ],
});
