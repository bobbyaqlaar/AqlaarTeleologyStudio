import assert from "node:assert/strict";
import { test } from "node:test";
import { prioritizeGapUnits } from "@/lib/alignment/gap-priority";
import type { AlignmentUnit } from "@/lib/types";

function unit(
  functionUnit: string | null,
  score: number,
): AlignmentUnit {
  return {
    functionUnit: functionUnit as AlignmentUnit["functionUnit"],
    teleologyRowId: null,
    approvalStatus: "draft",
    goals: [],
    gaps: [],
    ambitions: [],
    orgAmbitions: {
      revenue: [],
      cost: [],
      cx: [],
      ttm: [],
      ix: [],
      risk: [],
      brand: [],
    },
    evidence: {
      stepCount: 0,
      stepsWithSystems: 0,
      systems: [],
      ontologyClasses: 0,
      bpmnLinkedClasses: 0,
      goalLinkedClasses: 0,
      openComments: 0,
      commentCount: 0,
      stepNames: [],
    },
    score,
    scoreBreakdown: {
      goalsDefined: 0,
      processEvidence: 0,
      systemCoverage: 0,
      ontologyCoverage: 0,
      goalTraceability: 0,
      feedbackClear: 0,
    },
  };
}

test("prioritizeGapUnits sorts lowest score first", () => {
  const sorted = prioritizeGapUnits([
    unit("sales", 80),
    unit(null, 40),
    unit("operations", 20),
  ]);
  assert.equal(sorted[0]?.functionUnit, "operations");
  assert.equal(sorted[1]?.functionUnit, null);
  assert.equal(sorted[2]?.functionUnit, "sales");
});
