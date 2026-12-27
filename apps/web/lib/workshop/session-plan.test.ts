import assert from "node:assert/strict";
import { test } from "node:test";

import {
  EMPTY_SESSION_PLAN,
  objectivesForPlan,
  planStreams,
  sessionPlanLabel,
  slidesForPlan,
  subProcessChoices,
  type PlanTask,
  type SessionAttendee,
} from "./session-plan";
import type { WorkshopStreamData } from "./types";

const sales: PlanTask = {
  id: "Task_3_4_1_1",
  functionUnit: "sales",
  differsFromBaseline: false,
};
const finance: PlanTask = {
  id: "Task_3_5_1_1",
  functionUnit: "finance",
  differsFromBaseline: true,
};
const custom: PlanTask = {
  id: "Task_custom",
  functionUnit: "sales",
  differsFromBaseline: false,
};

const consultant: SessionAttendee = {
  userId: "user-consultant",
  displayName: "Alex Morgan",
  functionUnits: ["finance"],
};
const stakeholder: SessionAttendee = {
  userId: "user-stakeholder",
  displayName: "Jordan Lee",
  functionUnits: [],
};

function stream(
  streamType: WorkshopStreamData["streamType"],
  tasks: PlanTask[],
): WorkshopStreamData {
  return {
    streamType,
    approvalStatus: "draft",
    tasks: tasks.map((task) => ({
      ...task,
      functionUnit: task.functionUnit ?? undefined,
      name: task.id,
      systems: [],
    })),
    classes: [],
    teleologyRows: [],
    comments: [],
  };
}

test("an empty plan is not a slide per step", () => {
  const slides = slidesForPlan(
    { streams: [stream("o2c", [sales, finance])], alignment: null },
    EMPTY_SESSION_PLAN,
    [],
  );
  assert.equal(slides.length, 0);
});

test("one sub-process does not bring the other steps", () => {
  const decision = planStreams(
    [stream("o2c", [sales, finance, custom])],
    { ...EMPTY_SESSION_PLAN, subProcesses: ["3.4.1"] },
    [],
  );
  assert.equal(decision.status, "ready");
  assert.deepEqual(
    decision.streams[0]?.tasks.map((task) => task.id),
    ["Task_3_4_1_1"],
  );
  const slides = slidesForPlan(
    { streams: [stream("o2c", [sales, finance])], alignment: null },
    { ...EMPTY_SESSION_PLAN, subProcesses: ["3.4.1"] },
    [],
  );
  assert.deepEqual(
    slides.filter((slide) => slide.kind === "step").map((slide) => slide.taskId),
    ["Task_3_4_1_1"],
  );
});

test("a function unit and a changed step each limit the deck", () => {
  const byUnit = planStreams(
    [stream("o2c", [sales, finance])],
    { ...EMPTY_SESSION_PLAN, functionUnits: ["sales"] },
    [],
  );
  assert.deepEqual(
    byUnit.streams[0]?.tasks.map((task) => task.id),
    ["Task_3_4_1_1"],
  );
  const changed = planStreams(
    [stream("o2c", [sales, finance])],
    { ...EMPTY_SESSION_PLAN, changedOnly: true },
    [],
  );
  assert.deepEqual(
    changed.streams[0]?.tasks.map((task) => task.id),
    ["Task_3_5_1_1"],
  );
});

test("an attendee brings only the function units on the participant record", () => {
  const decision = planStreams(
    [stream("o2c", [sales, finance])],
    { ...EMPTY_SESSION_PLAN, attendeeIds: [consultant.userId] },
    [consultant],
  );
  assert.deepEqual(
    decision.streams[0]?.tasks.map((task) => task.id),
    ["Task_3_5_1_1"],
  );
  assert.match(sessionPlanLabel(
    { ...EMPTY_SESSION_PLAN, attendeeIds: [consultant.userId] },
    [consultant],
  ), /Finance/);
  assert.match(sessionPlanLabel(
    { ...EMPTY_SESSION_PLAN, attendeeIds: [consultant.userId] },
    [consultant],
  ), /Alex Morgan/);
});

test("an attendee with no function unit is not every step", () => {
  const decision = planStreams(
    [stream("o2c", [sales, finance]), stream("p2p", [sales])],
    { ...EMPTY_SESSION_PLAN, attendeeIds: [stakeholder.userId] },
    [stakeholder],
  );
  assert.equal(decision.status, "no-steps");
  assert.match(
    decision.reason ?? "",
    /no function unit on the participant record/,
  );
  assert.equal(decision.streams.length, 0);
});

test("a stream with no matching step is omitted", () => {
  const decision = planStreams(
    [stream("o2c", [sales]), stream("p2p", [finance])],
    { ...EMPTY_SESSION_PLAN, functionUnits: ["sales"] },
    [],
  );
  assert.deepEqual(
    decision.streams.map((item) => item.streamType),
    ["o2c"],
  );
  assert.deepEqual(decision.omitted, ["p2p"]);
});

test("an unlinked objective stays out unless its function unit is in the plan", () => {
  const objectives = [
    { functionUnit: "sales", implementingStepIds: [] as string[] },
    { functionUnit: "finance", implementingStepIds: ["Task_3_5_1_1"] },
  ];
  assert.equal(
    objectivesForPlan(objectives, new Set(["Task_3_4_1_1"]), null).length,
    0,
  );
  const withUnit = objectivesForPlan(
    objectives,
    new Set(["Task_3_4_1_1"]),
    ["sales"],
  );
  assert.deepEqual(
    withUnit.map((objective) => objective.functionUnit),
    ["sales"],
  );
});

test("sub-process choices count the steps under each code", () => {
  const choices = subProcessChoices([sales.id, finance.id, custom.id]);
  const l3 = choices.find((choice) => choice.code === "3.4.1");
  assert.equal(l3?.depth, 3);
  assert.equal(l3?.stepCount, 1);
  assert.equal(choices.find((choice) => choice.code === "no-code")?.stepCount, 1);
});
