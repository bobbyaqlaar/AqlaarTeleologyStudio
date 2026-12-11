import { test } from "@playwright/test";
import { runDemoRecordingFlow } from "./lib/demo-recording-flow";
import {
  MODEL_STEPS_IN_DEMO_FLOW,
  testTimeoutFor,
} from "../lib/testing/budgets";

/**
 * Validates docs/DemoScript.md (consultant parallel discovery: value stream,
 * ontology, teleology, then join / sign-off) against the live stack.
 * Run: npm run test:e2e -- e2e/demo-script.spec.ts
 */
test("demo recording script: consultant discovers value stream, ontology, and teleology together", async ({
  page,
  request,
}) => {
  // PB-128: two model steps at MODEL_STEP each, plus the journey. The config's
  // default is testTimeoutFor(0) so specs with no model step fail fast.
  test.setTimeout(testTimeoutFor(MODEL_STEPS_IN_DEMO_FLOW));

  await runDemoRecordingFlow(page, request, {
    clientName: "Globex Telecom",
    engagementName: `Demo Globex ${Date.now()}`,
    includeExports: true,
  });
});
