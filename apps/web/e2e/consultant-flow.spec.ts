import { test } from "@playwright/test";
import { runDemoRecordingFlow } from "./lib/demo-recording-flow";
import {
  MODEL_STEPS_IN_DEMO_FLOW,
  testTimeoutFor,
} from "../lib/testing/budgets";

/**
 * Full consultant workflow against the real stack (Postgres + Fuseki + API).
 * Mirrors the core path in docs/DemoScript.md without PDF/audit teardown extras.
 */
test("consultant flow: create → load O2C → tag → thesaurus map → teleology → review approve", async ({
  page,
  request,
}) => {
  // PB-128: two model steps at MODEL_STEP each, plus the journey. The config's
  // default is testTimeoutFor(0) so specs with no model step fail fast.
  test.setTimeout(testTimeoutFor(MODEL_STEPS_IN_DEMO_FLOW));

  await runDemoRecordingFlow(page, request, { includeExports: false });
});
