import { test } from "@playwright/test";
import { runParallelConsultantDiscovery } from "./lib/demo-recording-flow";

/**
 * Live parallel demo: consultant notebooks for value stream, ontology, and
 * teleology run as concurrent pages after the O2C spine is loaded.
 * See docs/DemoScript.md Scene 4.
 */
test("consultant parallel discovery: value stream + ontology + teleology", async ({
  page,
  context,
  request,
}) => {
  await runParallelConsultantDiscovery(page, context, request, {
    clientName: "Globex Telecom",
    engagementName: `Demo Globex parallel ${Date.now()}`,
    keepEngagement: true,
  });
});
