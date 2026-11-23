import assert from "node:assert/strict";
import { test } from "node:test";
import {
  activeProcessCount,
  buildCustomFunctionId,
  buildInitialScopeRows,
  buildStep1ConfigPayload,
  canDeleteFunction,
  copiedTemplateTag,
  createBlankCustomProcess,
  nextPaletteToken,
  orderedVerticalColumns,
  selectMatrixCell,
  switchCustomerVertical,
  toggleMatrixRowEnabled,
} from "./step1-model";
import type { Engagement, EnterpriseFunction } from "@/lib/types";

function sampleEngagement(): Engagement {
  return {
    id: "eng-step1",
    name: "Discovery",
    client: "Northstar",
    status: "draft",
    industry: "telecom",
    participants: [],
    functionUnits: ["sales", "finance"],
    enterpriseFunctions: [
      {
        id: "sales",
        label: "Commercial Sales",
        standardId: "sales",
        isCustom: false,
        token: "fn-sales",
        usageCount: 2,
      },
      {
        id: "finance",
        label: "Finance",
        standardId: "finance",
        isCustom: false,
        token: "fn-finance",
        usageCount: 0,
      },
    ],
    valueStreams: [
      {
        id: "s1",
        type: "o2c",
        label: "Order to Cash",
        enabled: true,
        origin: "native",
        sourceIndustry: "telecom",
        baselineId: "baseline-telecom-o2c",
        baselineLoaded: true,
        approvalStatus: "draft",
      },
      {
        id: "s2",
        type: "p2p",
        label: "Procure to Pay",
        enabled: true,
        origin: "native",
        sourceIndustry: "telecom",
        baselineId: "baseline-telecom-p2p",
        baselineLoaded: true,
        approvalStatus: "draft",
      },
    ],
    valueStreamConfig: [
      {
        type: "o2c",
        label: "Order to Cash",
        enabled: true,
        origin: "native",
        sourceIndustry: "telecom",
      },
      {
        type: "p2p",
        label: "Procure to Pay",
        enabled: true,
        origin: "native",
        sourceIndustry: "telecom",
      },
    ],
    createdAt: "",
    updatedAt: "",
  };
}

test("Column 1 pins customer vertical and sorts remaining verticals", () => {
  assert.deepEqual(
    orderedVerticalColumns("telecom", ["utilities", "generic", "retail", "telecom"]),
    ["telecom", "generic", "retail", "utilities"],
  );
});

test("selectMatrixCell enforces max 1 template per family row and emits Copied template tag", () => {
  const { matrixRows } = buildInitialScopeRows(sampleEngagement());
  const copied = selectMatrixCell(matrixRows, "o2c", "retail", "telecom");
  const o2c = copied.find((row) => row.familyType === "o2c");
  const p2p = copied.find((row) => row.familyType === "p2p");

  assert.ok(o2c);
  assert.ok(p2p);
  assert.equal(o2c.selectedIndustry, "retail");
  assert.equal(o2c.origin, "copied");
  assert.equal(
    copiedTemplateTag(o2c, "telecom", (v) => v.toUpperCase()),
    "Copied template · from RETAIL",
  );
  assert.equal(copiedTemplateTag(p2p, "telecom", (v) => v.toUpperCase()), null);

  // Switching the same row back to Column 1 removes copied provenance.
  const reverted = selectMatrixCell(copied, "o2c", "telecom", "telecom");
  const o2cNative = reverted.find((row) => row.familyType === "o2c");
  assert.ok(o2cNative);
  assert.equal(o2cNative.origin, "native");
  assert.equal(copiedTemplateTag(o2cNative, "telecom", (v) => v), null);
});

test("switchCustomerVertical auto-loads native templates or keeps copied selections", () => {
  const { matrixRows } = buildInitialScopeRows(sampleEngagement());
  const withCopied = selectMatrixCell(matrixRows, "o2c", "retail", "telecom");

  const kept = switchCustomerVertical(withCopied, "utilities", "keep-copied");
  assert.equal(kept.find((r) => r.familyType === "o2c")?.selectedIndustry, "retail");
  assert.equal(kept.find((r) => r.familyType === "o2c")?.origin, "copied");
  assert.equal(kept.find((r) => r.familyType === "p2p")?.selectedIndustry, "utilities");
  assert.equal(kept.find((r) => r.familyType === "p2p")?.origin, "native");

  const replaced = switchCustomerVertical(withCopied, "utilities", "replace-all");
  assert.ok(replaced.every((r) => r.selectedIndustry === "utilities" && r.origin === "native"));
});

test("toggleMatrixRowEnabled prevents disabling the last active process", () => {
  const { matrixRows } = buildInitialScopeRows(sampleEngagement());
  let rows = matrixRows;
  for (const family of ["p2p", "c2m", "h2r", "t2r"] as const) {
    rows = toggleMatrixRowEnabled(rows, [], family);
  }
  assert.equal(activeProcessCount(rows, []), 1);
  // Attempting to disable the last remaining row is ignored.
  const unchanged = toggleMatrixRowEnabled(rows, [], "o2c");
  assert.equal(activeProcessCount(unchanged, []), 1);
});

test("createBlankCustomProcess takes name only with no lead or participating functions", () => {
  const first = createBlankCustomProcess("Claims Intake", ["o2c", "p2p"]);
  assert.deepEqual(Object.keys(first).sort(), [
    "enabled",
    "label",
    "origin",
    "type",
  ]);
  assert.equal(first.type, "custom-claims-intake");
  assert.equal(first.label, "Claims Intake");
  assert.equal(first.origin, "custom");

  const second = createBlankCustomProcess("Claims Intake", [first.type]);
  assert.equal(second.type, "custom-claims-intake-2");
});

test("Enterprise Functions directory guards in-use deletion and assigns palette tokens", () => {
  const fns: EnterpriseFunction[] = [
    {
      id: "sales",
      label: "Commercial",
      standardId: "sales",
      isCustom: false,
      token: "fn-sales",
      usageCount: 3,
    },
    {
      id: "finance",
      label: "Finance",
      standardId: "finance",
      isCustom: false,
      token: "fn-finance",
      usageCount: 0,
    },
  ];

  assert.equal(canDeleteFunction(fns[0], fns.length).allowed, false);
  assert.match(canDeleteFunction(fns[0], fns.length).reason ?? "", /3 tagged items/);
  assert.equal(canDeleteFunction(fns[1], fns.length).allowed, true);
  assert.equal(canDeleteFunction(fns[1], 1).allowed, false);

  const customId = buildCustomFunctionId("Risk & Compliance", ["sales", "finance"]);
  assert.equal(customId, "custom-risk-compliance");
  const token = nextPaletteToken(fns);
  assert.notEqual(token, "fn-sales");
  assert.notEqual(token, "fn-finance");
});

test("buildStep1ConfigPayload emits autoLoadTemplates, provenance, and custom functions", () => {
  const eng = sampleEngagement();
  const { matrixRows } = buildInitialScopeRows(eng);
  const copied = selectMatrixCell(matrixRows, "o2c", "retail", "telecom");
  const custom = createBlankCustomProcess("Regulatory Review", ["o2c"]);
  const payload = buildStep1ConfigPayload(
    "telecom",
    copied,
    [custom],
    eng.enterpriseFunctions ?? [],
  );

  assert.equal(payload.industry, "telecom");
  assert.equal(payload.autoLoadTemplates, true);
  const o2c = payload.valueStreams.find((s) => s.type === "o2c");
  const customEntry = payload.valueStreams.find((s) => s.type === "custom-regulatory-review");
  assert.equal(o2c?.origin, "copied");
  assert.equal(o2c?.sourceIndustry, "retail");
  assert.equal(customEntry?.origin, "custom");
  assert.equal(customEntry?.sourceIndustry, null);
  assert.equal(payload.enterpriseFunctions?.[0]?.label, "Commercial Sales");
});
