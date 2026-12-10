import assert from "node:assert/strict";
import { test } from "node:test";

import {
  ONTOLOGY_SLOW_ACTION_MS,
  type OntologyActionKind,
  describeActionFailure,
  describeActionRefused,
  describePendingAction,
  describeSlowAction,
  describeSlowWork,
  runWithSlowNotice,
} from "@/lib/ontology/action-outcome";

const KINDS: OntologyActionKind[] = ["map", "unmap", "promote", "demote"];

interface FakeTimers {
  setTimer: (fn: () => void, ms: number) => unknown;
  clearTimer: (handle: unknown) => void;
  armed: { fn: () => void; ms: number; handle: number }[];
  cleared: unknown[];
  fire: () => void;
}

function fakeTimers(): FakeTimers {
  const timers: FakeTimers = {
    armed: [],
    cleared: [],
    setTimer(fn, ms) {
      const handle = timers.armed.length + 1;
      timers.armed.push({ fn, ms, handle });
      return handle;
    },
    clearTimer(handle) {
      timers.cleared.push(handle);
    },
    fire() {
      for (const timer of timers.armed) {
        timer.fn();
      }
    },
  };
  return timers;
}

function deferred<T>(): {
  promise: Promise<T>;
  resolve: (value: T) => void;
  reject: (error: unknown) => void;
} {
  let resolve!: (value: T) => void;
  let reject!: (error: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

test("every action has a pending label and none of them is empty", () => {
  assert.equal(describePendingAction("map"), "Mapping…");
  assert.equal(describePendingAction("unmap"), "Removing…");
  assert.equal(describePendingAction("promote"), "Promoting…");
  assert.equal(describePendingAction("demote"), "Demoting…");
});

test("the slow notice names the action and does not claim failure", () => {
  // PB-125: the request that provoked this took 120s and then landed. Saying
  // "failed" would be a second wrong answer, so the wording says what is known
  // — the server has not answered — and that the write may still arrive.
  const promote = describeSlowAction("promote");
  assert.match(promote, /Promoting/);
  assert.match(promote, /8 seconds/);
  assert.match(promote, /not answered/);
  assert.doesNotMatch(promote, /failed/i);
  assert.doesNotMatch(promote, /succeeded/i);
  for (const kind of KINDS) {
    assert.doesNotMatch(describeSlowAction(kind), /failed/i);
    assert.notEqual(describeSlowAction(kind), "");
  }
});

test("work that is not a concept action gets the same sentence", () => {
  // PB-127: seven other handlers on this screen had the same silence. They
  // supply a gerund instead of OntologyActionKind growing names for things
  // that are not concept actions.
  const saving = describeSlowWork("Saving the class", 8_000);
  assert.match(saving, /^Saving the class is taking longer than usual/);
  assert.match(saving, /8 seconds/);
  assert.doesNotMatch(saving, /failed/i);
  // And the four concept actions are the same sentence, not a second copy.
  assert.equal(
    describeSlowAction("promote", 8_000),
    describeSlowWork("Promoting the seed", 8_000),
  );
});

test("the slow notice quotes the deadline it was given", () => {
  assert.match(describeSlowAction("promote", 20_000), /20 seconds/);
  assert.doesNotMatch(describeSlowAction("promote", 20_000), /8 seconds/);
});

test("failure keeps the server's own words when there are any", () => {
  assert.equal(
    describeActionFailure("promote", "Map the thesaurus concept before promoting a seed"),
    "Map the thesaurus concept before promoting a seed",
  );
  assert.equal(describeActionFailure("promote"), "Promote failed.");
  assert.equal(describeActionFailure("demote"), "Demote failed.");
  assert.equal(describeActionFailure("map"), "Concept map failed.");
  assert.equal(describeActionFailure("unmap"), "Unmap failed.");
  assert.equal(describeActionFailure("promote", "   "), "Promote failed.");
});

test("a refused action says what is missing instead of nothing", () => {
  // The guard exits in ontology-workspace used to `return` without a word.
  assert.match(describeActionRefused("promote", "no-selection"), /Select a class/);
  assert.match(describeActionRefused("promote", "not-editable"), /cannot/i);
  for (const kind of KINDS) {
    assert.notEqual(describeActionRefused(kind, "no-selection"), "");
    assert.notEqual(describeActionRefused(kind, "not-editable"), "");
  }
});

test("a fast action never shows the notice and disarms the timer", async () => {
  const timers = fakeTimers();
  let slow = 0;
  const value = await runWithSlowNotice({
    run: async () => "done",
    onSlow: () => {
      slow += 1;
    },
    timers,
  });
  assert.equal(value, "done");
  assert.equal(slow, 0);
  assert.equal(timers.armed.length, 1);
  assert.equal(timers.armed[0].ms, ONTOLOGY_SLOW_ACTION_MS);
  assert.deepEqual(timers.cleared, [timers.armed[0].handle]);
});

test("a failing action rethrows and still disarms the timer", async () => {
  const timers = fakeTimers();
  let slow = 0;
  await assert.rejects(
    runWithSlowNotice({
      run: async () => {
        throw new Error("boom");
      },
      onSlow: () => {
        slow += 1;
      },
      timers,
    }),
    /boom/,
  );
  assert.equal(slow, 0);
  assert.deepEqual(timers.cleared, [timers.armed[0].handle]);
});

test("a slow action shows the notice once and still returns its result", async () => {
  const timers = fakeTimers();
  const gate = deferred<string>();
  let slow = 0;
  const told: number[] = [];
  const pending = runWithSlowNotice({
    run: () => gate.promise,
    onSlow: (elapsedMs) => {
      slow += 1;
      told.push(elapsedMs);
    },
    delayMs: 1_500,
    timers,
  });
  timers.fire();
  timers.fire();
  assert.equal(slow, 1);
  // The notice is told the deadline that elapsed, so the wording cannot drift
  // from the timer.
  assert.deepEqual(told, [1_500]);
  assert.equal(told[0], timers.armed[0].ms);
  gate.resolve("late but real");
  assert.equal(await pending, "late but real");
  assert.deepEqual(timers.cleared, [timers.armed[0].handle]);
});

test("the deadline is configurable and is the one armed", async () => {
  const timers = fakeTimers();
  await runWithSlowNotice({
    run: async () => 1,
    onSlow: () => {},
    delayMs: 250,
    timers,
  });
  assert.equal(timers.armed[0].ms, 250);
});

test("run is called exactly once", async () => {
  const timers = fakeTimers();
  let calls = 0;
  await runWithSlowNotice({
    run: async () => {
      calls += 1;
      return calls;
    },
    onSlow: () => {},
    timers,
  });
  assert.equal(calls, 1);
});

test("a notice that throws does not take the action down with it", async () => {
  // when-the-fallback-fails: the notice is the reporting path. If it breaks,
  // the action's own result is still what the caller gets.
  const timers = fakeTimers();
  const gate = deferred<string>();
  const pending = runWithSlowNotice({
    run: () => gate.promise,
    onSlow: () => {
      throw new Error("notice is broken");
    },
    timers,
  });
  timers.fire();
  gate.resolve("still fine");
  assert.equal(await pending, "still fine");
});
