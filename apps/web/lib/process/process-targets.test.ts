import assert from "node:assert/strict";
import { test } from "node:test";

import { CONNECTOR_FIXTURES } from "../mock/fixtures/connector-fixtures";
import { ensureProcessState } from "../mock/process-store";
import { bpmnStepStatus, missingProcessLinks } from "./process-targets";

test("a fixture connector target is not a mapped step", () => {
  const taskIds = new Set(["Task_3_4_1_1"]);
  for (const fixture of CONNECTOR_FIXTURES) {
    for (const mapping of fixture.defaultMappings) {
      if (mapping.targetType !== "bpmn_task") {
        continue;
      }
      assert.equal(mapping.targetField, "");
      assert.equal(bpmnStepStatus(mapping.targetField, taskIds), "unmapped");
    }
  }
  assert.equal(bpmnStepStatus("Task_validate", taskIds), "conflict");
  assert.equal(bpmnStepStatus("Task_3_4_1_1", taskIds), "ready");
});

test("a stored link to a missing step is named", () => {
  assert.deepEqual(
    missingProcessLinks(
      ["Task_3_4_1_1", "Task_requisition"],
      new Set(["Task_3_4_1_1"]),
    ),
    ["Task_requisition"],
  );
});

test("the local process seed is not the fixture catalog", () => {
  const state = ensureProcessState("eng-fresh", "p2p");
  assert.equal(state.bpmnXml.includes("Task_requisition"), false);
  assert.equal(state.bpmnXml.includes("Create requisition"), false);
  assert.deepEqual(state.elementMeta, {});
});
