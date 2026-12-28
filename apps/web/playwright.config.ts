import { defineConfig, devices } from "@playwright/test";
import { endpoint, portOf } from "./lib/config/endpoints";
import { UI_SETTLE, testTimeoutFor } from "./lib/testing/budgets";
import {
  KEYCLOAK_ISSUER,
  REQUIRED_API,
  REQUIRED_WEB,
} from "./e2e/lib/keycloak";

const WEB = endpoint("profiles.e2e.web");
const API = endpoint("profiles.e2e.api");
// PB-155, PB-163: the suite writes to a dataset and a database of its own, and
// `globalTeardown` deletes both. OTS_DATABASE_URL is blank so that one in the
// shell or in .env cannot win over OTS_DB_NAME.
const OWN_STORES = {
  FUSEKI_DATASET: endpoint("profiles.e2e.dataset"),
  OTS_DB_NAME: endpoint("profiles.e2e.database"),
  OTS_DATABASE_URL: "",
} as const;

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
  globalTeardown: "./e2e/lib/drop-e2e-data.ts",
  // PB-128: derived, not typed. `testTimeoutFor(0)` is the journey budget with
  // NO model step, so a spec that waits on no model still fails fast; the two
  // specs that call `runDemoRecordingFlow` raise their own from the same
  // function. `expect`'s default was 15_000, which every assertion that names
  // no budget inherited — and that is what `demo-script` died on at 2.5m,
  // waiting for a concept-map banner while the drafting agent was in flight.
  timeout: testTimeoutFor(0),
  expect: { timeout: UI_SETTLE },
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
      testIgnore: /(sso-required|production-errors)\.spec\.ts/,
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
        // Playwright starts these in order, so the second API finds it migrated.
        "cd ../.. && uv run --with-requirements services/api/requirements.txt " +
        "python services/api/tests/own_database.py recreate && " +
        'uv run --with fastapi --with "uvicorn[standard]" --with sqlmodel ' +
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
        ...OWN_STORES,
        OTS_BASELINE_DIR: "data/baselines",
        OTS_THESAURUS_DIR: "data/thesaurus",
        // PB-129: no model at all. services/api/llm_stub.py answers from the
        // prompt it is given, with no fallback, so a run neither waits for
        // inference nor bills a hosted call (PB-124). The real ollama path is
        // covered by services/api/tests/test_llm_live_ollama.py instead.
        OTS_LLM_PROVIDER: "stub",
      },
      url: `${API}/api/v1/engagements`,
      // One already running writes to its own database, not to the suite's.
      reuseExistingServer: false,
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
        ...OWN_STORES,
        OTS_BASELINE_DIR: "data/baselines",
        OTS_THESAURUS_DIR: "data/thesaurus",
        // PB-129, as above: the auth-required server is a test server too.
        OTS_LLM_PROVIDER: "stub",
      },
      url: `${REQUIRED_API}/api/v1/engagements`,
      // One already running writes to its own database, not to the suite's.
      reuseExistingServer: false,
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
