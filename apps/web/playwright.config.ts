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
        // No credential and no endpoint here (PB-118, PB-119): the API loads the
        // gitignored .env itself before it imports db or fuseki_client
        // (services/api/main.py:15), and reads its endpoints from
        // apps/web/config/endpoints.json. Only the run-specific paths, which are
        // relative to this runner's cwd, stay.
        OTS_BASELINE_DIR: "data/baselines",
        OTS_THESAURUS_DIR: "data/thesaurus",
        // PB-124: a local model, or nothing. Under this provider generate_json
        // has no fallback, so an e2e run cannot bill a hosted, closed-weights
        // call — which is how "your credit balance is too low" reached a spec.
        OTS_LLM_PROVIDER: "ollama",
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
        // As above: no credential here. These three are this server's reason to
        // exist (auth-required mode) rather than configuration it could read.
        OTS_AUTH_MODE: "required",
        OTS_OIDC_ISSUER: KEYCLOAK_ISSUER,
        OTS_BASELINE_DIR: "data/baselines",
        OTS_THESAURUS_DIR: "data/thesaurus",
        // PB-124, as above: the auth-required server is a test server too.
        OTS_LLM_PROVIDER: "ollama",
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
