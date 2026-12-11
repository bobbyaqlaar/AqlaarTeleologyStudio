import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import {
  API_WRITE,
  BASELINE_LOAD,
  JOURNEY_OVERHEAD,
  MEASURED_SLOWEST_MODEL_MS,
  MODEL_STEP,
  MODEL_STEPS_IN_DEMO_FLOW,
  UI_SETTLE,
  describeMissingBudget,
  describeModelWait,
  testTimeoutFor,
} from "@/lib/testing/budgets";

/** apps/web, from this file's own location. */
const WEB = join(dirname(fileURLToPath(import.meta.url)), "..", "..");

test("every budget is a positive whole number of milliseconds", () => {
  for (const ms of [UI_SETTLE, API_WRITE, BASELINE_LOAD, MODEL_STEP, JOURNEY_OVERHEAD]) {
    assert.ok(Number.isInteger(ms), `${ms} is not an integer`);
    assert.ok(ms > 0, `${ms} is not positive`);
  }
});

test("the budgets are ordered by what they wait for", () => {
  // A screen settling cannot be allowed more than a baseline load, and
  // nothing may be allowed more than the model. If this ordering breaks, one
  // of them was edited without thinking about the others.
  assert.ok(UI_SETTLE <= API_WRITE);
  assert.ok(API_WRITE < BASELINE_LOAD);
  assert.ok(BASELINE_LOAD < MODEL_STEP);
});

test("the model budget covers the slowest reading we actually took", () => {
  // PB-128. The pin: `draft-initiatives` measured 206.2s on 2026-12-12 with
  // qwen3:4b. Lowering MODEL_STEP back towards the old 120_000 fails here
  // rather than failing a spec twenty minutes into a suite run.
  assert.equal(MEASURED_SLOWEST_MODEL_MS, 206_200);
  assert.ok(MODEL_STEP >= MEASURED_SLOWEST_MODEL_MS);
  assert.ok(
    MODEL_STEP >= MEASURED_SLOWEST_MODEL_MS * 1.2,
    `MODEL_STEP ${MODEL_STEP} leaves under 20% over the measured ${MEASURED_SLOWEST_MODEL_MS}`,
  );
});

test("the UI and write budgets are NOT raised for a slow model", () => {
  // Raising a budget makes a slower product pass. Only the model budget moves
  // in PB-128, and these two are the values the suite already used.
  assert.equal(UI_SETTLE, 30_000);
  assert.equal(API_WRITE, 30_000);
  assert.equal(BASELINE_LOAD, 90_000);
});

test("a test timeout is derived from the model steps inside it", () => {
  assert.equal(testTimeoutFor(0), JOURNEY_OVERHEAD);
  assert.equal(testTimeoutFor(1), MODEL_STEP + JOURNEY_OVERHEAD);
  assert.equal(testTimeoutFor(2), 2 * MODEL_STEP + JOURNEY_OVERHEAD);
  assert.ok(testTimeoutFor(1) > testTimeoutFor(0));
});

test("a nonsense step count is refused rather than absorbed", () => {
  assert.throws(() => testTimeoutFor(-1), /model steps/i);
  assert.throws(() => testTimeoutFor(1.5), /model steps/i);
  assert.throws(() => testTimeoutFor(Number.NaN), /model steps/i);
});

test("the demo flow's model-step count is pinned", () => {
  // The helper guards its own budget against this number, and the two specs
  // that call it set their timeout from it. A third model step added to the
  // flow without changing this is a budget that silently stops covering it.
  assert.equal(MODEL_STEPS_IN_DEMO_FLOW, 2);
  assert.equal(testTimeoutFor(MODEL_STEPS_IN_DEMO_FLOW), 900_000);
});

test("a model wait that expires says it was waiting for a model", () => {
  // Playwright's own message is "element(s) not found", which reads as a UI
  // defect — and a previous session read it that way and went looking for one.
  const message = describeModelWait("solution options", MODEL_STEP);
  assert.match(message, /solution options/);
  assert.match(message, /local model/i);
  assert.match(message, /300s/);
  assert.doesNotMatch(message, /element/i);
});

test("a spec whose timeout cannot cover the flow is told what to add", () => {
  const message = describeMissingBudget(300_000, 900_000);
  assert.match(message, /300_000|300000|300s/);
  assert.match(message, /900_000|900000|900s/);
  assert.match(message, /test\.setTimeout/);
  assert.match(message, /testTimeoutFor/);
});

test("the Playwright config derives its budgets instead of repeating them", () => {
  // declared-vs-enforced. Naming the budgets in one module is worth nothing if
  // the config keeps its own copy of the numbers, which is what it had.
  const config = readFileSync(join(WEB, "playwright.config.ts"), "utf8");
  assert.ok(config.length > 1000, `config read as ${config.length} chars`);
  assert.match(config, /from "\.\/lib\/testing\/budgets"/);
  assert.match(config, /timeout: testTimeoutFor\(0\)/);
  assert.match(config, /expect: \{ timeout: UI_SETTLE \}/);
  assert.doesNotMatch(config, /timeout: 300_000/);
  assert.doesNotMatch(config, /timeout: 15_000/);
});

test("no e2e file carries a bare timeout number any more", () => {
  // The sweep that makes the module the only place a budget is set. A floor on
  // the file count, so a broken walk reads as broken rather than as clean.
  const dir = join(WEB, "e2e");
  const files: string[] = [];
  const walk = (at: string): void => {
    for (const entry of readdirSync(at, { withFileTypes: true })) {
      const full = join(at, entry.name);
      if (entry.isDirectory()) {
        walk(full);
      } else if (entry.name.endsWith(".ts")) {
        files.push(full);
      }
    }
  };
  walk(dir);
  assert.ok(files.length >= 10, `the sweep read only ${files.length} e2e files`);

  const offenders: string[] = [];
  for (const file of files) {
    for (const [index, line] of readFileSync(file, "utf8")
      .split("\n")
      .entries()) {
      // Pass 1: `timeout:` alone missed `test.setTimeout(900_000)`, which this
      // change itself introduced as an idiom. Both forms set a budget.
      if (/timeout:\s*[0-9]/.test(line) || /setTimeout\(\s*[0-9]/.test(line)) {
        offenders.push(`${relative(WEB, file)}:${index + 1}`);
      }
    }
  }
  assert.deepEqual(offenders, [], `bare timeout literals: ${offenders.join(", ")}`);
});
