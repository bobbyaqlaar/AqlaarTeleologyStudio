import { test } from "@playwright/test";
import { runDemoRecordingFlow } from "./lib/demo-recording-flow";

/**
 * Validates docs/DemoScript.md (consultant parallel discovery: value stream,
 * ontology, teleology, then join / sign-off) against the live stack.
 * Run: npm run test:e2e -- e2e/demo-script.spec.ts
 */
test("demo recording script: consultant discovers value stream, ontology, and teleology together", async ({
  page,
  request,
}) => {
  await runDemoRecordingFlow(page, request, {
    clientName: "Globex Telecom",
    engagementName: `Demo Globex ${Date.now()}`,
    includeExports: true,
  });
});
