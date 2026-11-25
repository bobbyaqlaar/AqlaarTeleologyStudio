import assert from "node:assert/strict";
import { test } from "node:test";

import { tasksFromStoredProcess } from "./stored-tasks";

test("empty process XML is an empty task list", () => {
  const tasks = tasksFromStoredProcess({ bpmnXml: "", elementMeta: {} });
  assert.deepEqual(tasks, []);
});

test("a stored task is that task, not a fixture step", () => {
  const xml = `<bpmn:task id="Task_3_4_1_1" name="Accept order" />`;
  const tasks = tasksFromStoredProcess({
    bpmnXml: xml,
    elementMeta: { Task_3_4_1_1: { functionUnit: "sales" } },
  });
  assert.deepEqual(
    tasks.map((task) => task.id),
    ["Task_3_4_1_1"],
  );
  assert.equal(tasks[0]?.functionUnit, "sales");
  assert.equal(
    tasks.some((task) => task.id === "Task_credit"),
    false,
  );
});
