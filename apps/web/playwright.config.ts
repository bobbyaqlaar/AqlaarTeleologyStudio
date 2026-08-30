import { defineConfig, devices } from "@playwright/test";
import {
  KEYCLOAK_ISSUER,
  REQUIRED_API,
  REQUIRED_WEB,
} from "./e2e/lib/keycloak";

/**
 * E2E for the consultant flow against the real stack.
 *
 * Prerequisites: `docker compose up -d postgres fuseki` from the repo root
 * (the API webServer below needs both). Project `sso-required` **fails** if
 * Keycloak is not up on :8081 (fail-closed). Optional chromium SSO specs skip.
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 300_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: "http://localhost:3100",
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
      command: "npm run dev -- -p 3100",
      url: "http://localhost:3100",
      reuseExistingServer: true,
      timeout: 120_000,
    },
    {
      command:
        'cd ../.. && uv run --with fastapi --with "uvicorn[standard]" --with sqlmodel ' +
        '--with "psycopg[binary]" --with anthropic --with python-dotenv ' +
        '--with httpx --with alembic --with reportlab --with "pyjwt[crypto]" ' +
        'python -m uvicorn main:app --app-dir services/api --port 8000',
      cwd: ".",
      env: {
        OTS_DATABASE_URL: "postgresql+psycopg://ots:ots@localhost:5434/ots",
        FUSEKI_URL: "http://localhost:3030",
        FUSEKI_DATASET: "ots",
        FUSEKI_USER: "admin",
        FUSEKI_PASSWORD: "admin",
        OTS_BASELINE_DIR: "data/baselines",
        OTS_THESAURUS_DIR: "data/thesaurus",
      },
      url: "http://localhost:8000/api/v1/engagements",
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
    {
      command:
        'cd ../.. && uv run --with fastapi --with "uvicorn[standard]" --with sqlmodel ' +
        '--with "psycopg[binary]" --with anthropic --with python-dotenv ' +
        '--with httpx --with alembic --with reportlab --with "pyjwt[crypto]" ' +
        'python -m uvicorn main:app --app-dir services/api --port 8001',
      cwd: ".",
      env: {
        OTS_DATABASE_URL: "postgresql+psycopg://ots:ots@localhost:5434/ots",
        OTS_AUTH_MODE: "required",
        OTS_OIDC_ISSUER: KEYCLOAK_ISSUER,
        FUSEKI_URL: "http://localhost:3030",
        FUSEKI_DATASET: "ots",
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
      command: "npm run dev -- -p 3101",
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
