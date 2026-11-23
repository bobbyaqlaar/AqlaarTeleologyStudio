import assert from "node:assert/strict";
import { test } from "node:test";
import {
  deriveParticipatingFunctions,
  isCustomStreamId,
  parseProcessStreamId,
  resolveFunctionDisplay,
  resolveStreamDisplay,
} from "./current-flow-model";
import type { EnterpriseFunction, ValueStream } from "@/lib/types";

const SAMPLE_FUNCTIONS: EnterpriseFunction[] = [
  {
    id: "sales",
    label: "Revenue Ops",
    standardId: "sales",
    isCustom: false,
    token: "fn-sales",
    usageCount: 2,
  },
  {
    id: "custom-field-ops",
    label: "Field Operations",
    standardId: null,
    isCustom: true,
    token: "fn-operations",
    usageCount: 1,
  },
];

test("parseProcessStreamId accepts canonical streams and custom slugs, rejects invalid", () => {
  assert.equal(parseProcessStreamId("o2c"), "o2c");
  assert.equal(parseProcessStreamId("t2r"), "t2r");
  assert.equal(
    parseProcessStreamId("custom-partner-onboarding"),
    "custom-partner-onboarding",
  );
  assert.equal(isCustomStreamId("custom-partner-onboarding"), true);
  assert.equal(isCustomStreamId("o2c"), false);
  assert.equal(parseProcessStreamId("unknown-stream"), null);
  assert.equal(parseProcessStreamId("custom-Bad_Upper"), null);
});

test("resolveStreamDisplay surfaces client labels and exact provenance for native, copied, and custom", () => {
  const streams: ValueStream[] = [
    {
      id: "vs-1",
      type: "o2c",
      label: "Enterprise Order to Cash",
      origin: "copied",
      sourceIndustry: "telecom",
      baselineId: "baseline-telecom-o2c",
      baselineLoaded: true,
      approvalStatus: "draft",
    },
    {
      id: "vs-2",
      type: "custom-partner-onboarding" as ValueStream["type"],
      label: "Partner Onboarding",
      origin: "custom",
      sourceIndustry: null,
      baselineId: "custom-partner-onboarding",
      baselineLoaded: true,
      approvalStatus: "draft",
    },
  ];

  const copied = resolveStreamDisplay("o2c", "generic", streams);
  assert.equal(copied.label, "Enterprise Order to Cash");
  assert.equal(copied.shortLabel, "O2C");
  assert.equal(copied.origin, "copied");
  assert.equal(copied.provenanceLabel, "Copied template · from Telecom (TM Forum eTOM)");

  const custom = resolveStreamDisplay(
    "custom-partner-onboarding",
    "generic",
    streams,
  );
  assert.equal(custom.label, "Partner Onboarding");
  assert.equal(custom.shortLabel, "Partner Onboarding");
  assert.equal(custom.origin, "custom");
  assert.equal(custom.provenanceLabel, "Custom process · Created from scratch");

  const native = resolveStreamDisplay("p2p", "retail", streams);
  assert.equal(native.origin, "native");
  assert.equal(native.provenanceLabel, "Native · Retail (APQC)");
});

test("deriveParticipatingFunctions separates empty, untagged, client-renamed, and custom functions", () => {
  const empty = deriveParticipatingFunctions([], SAMPLE_FUNCTIONS);
  assert.equal(empty.totalSteps, 0);
  assert.equal(empty.taggedSteps, 0);
  assert.equal(empty.untaggedSteps, 0);
  assert.deepEqual(empty.participating, []);

  const mixed = deriveParticipatingFunctions(
    [
      { functionUnit: "sales" },
      { functionUnit: "sales" },
      { functionUnit: "custom-field-ops" },
      { functionUnit: undefined },
    ],
    SAMPLE_FUNCTIONS,
  );
  assert.equal(mixed.totalSteps, 4);
  assert.equal(mixed.taggedSteps, 3);
  assert.equal(mixed.untaggedSteps, 1);
  assert.equal(mixed.participating.length, 2);
  assert.equal(mixed.participating[0].fn.label, "Revenue Ops");
  assert.equal(mixed.participating[0].fn.standardLabel, "Sales");
  assert.equal(mixed.participating[0].stepCount, 2);
  assert.equal(mixed.participating[1].fn.id, "custom-field-ops");
  assert.equal(mixed.participating[1].fn.label, "Field Operations");
  assert.equal(mixed.participating[1].fn.isCustom, true);
  assert.equal(mixed.participating[1].stepCount, 1);
});

test("resolveFunctionDisplay handles renamed standard, custom, and unknown ids", () => {
  const renamed = resolveFunctionDisplay("sales", SAMPLE_FUNCTIONS);
  assert.equal(renamed?.label, "Revenue Ops");
  assert.equal(renamed?.standardLabel, "Sales");
  assert.equal(renamed?.dotClass, "bg-fn-sales");

  const custom = resolveFunctionDisplay("custom-field-ops", SAMPLE_FUNCTIONS);
  assert.equal(custom?.label, "Field Operations");
  assert.equal(custom?.dotClass, "bg-fn-operations");

  assert.equal(resolveFunctionDisplay(null, SAMPLE_FUNCTIONS), null);
});
