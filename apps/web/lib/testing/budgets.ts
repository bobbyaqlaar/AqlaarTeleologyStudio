/**
 * PB-128 — how long an e2e wait is allowed to take, and why.
 *
 * Every budget in `apps/web/e2e` was a bare literal, set when the LLM had no
 * credit and failed in milliseconds. PB-124 put the suite on a local model
 * that succeeds SLOWLY, and nothing was re-derived: `demo-script` waited 120s
 * for a step measured at 206.2s, twice, inside a 300s test timeout.
 *
 * Each constant below says what it waits for and what measurement set it.
 * Only `MODEL_STEP` was raised, and only against a recorded reading — raising a
 * budget makes a slower product pass, so the rest stay where the suite already
 * had them. `budgets.test.ts` fails if `MODEL_STEP` is lowered back under the
 * measurement, so a later "just bump it down" is a failing test rather than a
 * suite that breaks twenty minutes in.
 */

/**
 * The slowest model step actually measured, in ms.
 *
 * `POST /api/v1/agents/{eng}/draft-initiatives` → `200` in **206.2s**,
 * `source: heuristic+ollama`, measured 2026-12-12 against the running stack
 * with `OTS_LLM_PROVIDER=ollama` and `qwen3:4b` on the owner's machine.
 * `draft-ontology-links` read **195.3s** the same way under PB-124.
 *
 * It is two readings on one machine, not a percentile — see PB-103. Re-measure
 * rather than guess, and move `MODEL_STEP` with it.
 */
export const MEASURED_SLOWEST_MODEL_MS = 206_200;

/** A screen rendering from state that is already loaded. Unchanged. */
export const UI_SETTLE = 30_000;

/**
 * One API write and the banner that echoes it. Unchanged: PB-125 measured one
 * write at 3.0s idle and 6–12s with a model call in flight, so this is already
 * 2.5x the contended reading. The suite's failures here came from assertions
 * that named NO budget and inherited the config's 15s, not from this number.
 */
export const API_WRITE = 30_000;

/** A stream baseline into Fuseki. Unchanged; already the suite's maximum. */
export const BASELINE_LOAD = 90_000;

/**
 * The OIDC redirect back from Keycloak. Unchanged from the literal it replaces
 * (`e2e/lib/keycloak.ts:71`). The two SSO specs cannot run on this machine —
 * Keycloak's port is held by another project — so this one is named, not
 * re-measured.
 */
export const SSO_CALLBACK = 15_000;

/**
 * Anything whose answer comes from the local model. Raised from 120_000
 * against `MEASURED_SLOWEST_MODEL_MS` — about 1.45x the slowest reading.
 */
export const MODEL_STEP = 300_000;

/**
 * The non-model part of a full journey. The figure the whole test ran on
 * before this change, and `consultant-parallel-discovery` walks the same spine
 * inside 1.5m.
 */
export const JOURNEY_OVERHEAD = 300_000;

/**
 * Model steps inside `runDemoRecordingFlow`: solution options, then initiative
 * candidates. The helper guards its own timeout against this, so a third step
 * added without changing it is caught by `budgets.test.ts`.
 */
export const MODEL_STEPS_IN_DEMO_FLOW = 2;

/**
 * The per-test timeout a spec needs, given how many model steps it takes.
 *
 * Derived rather than typed, so the test timeout and the model budget cannot
 * drift apart. `playwright.config.ts` uses `testTimeoutFor(0)` — a spec with
 * no model step must still fail fast.
 */
export function testTimeoutFor(modelSteps: number): number {
  if (!Number.isInteger(modelSteps) || modelSteps < 0) {
    throw new Error(
      `model steps must be a whole number of steps, not ${modelSteps}`,
    );
  }
  return modelSteps * MODEL_STEP + JOURNEY_OVERHEAD;
}

const seconds = (ms: number): string => `${Math.round(ms / 1000)}s`;

/**
 * What a model wait says when it expires.
 *
 * Playwright's own message is "element(s) not found", which reads as a UI
 * defect — a previous session read it that way and went looking for one. This
 * names the step and the budget instead.
 */
export function describeModelWait(step: string, budgetMs: number): string {
  return (
    `the local model did not produce ${step} within ${seconds(budgetMs)} ` +
    `(MODEL_STEP). Slowest measured step: ${seconds(MEASURED_SLOWEST_MODEL_MS)}.`
  );
}

/** What a spec is told when its own timeout cannot cover the flow it called. */
export function describeMissingBudget(have: number, need: number): string {
  return (
    `this spec's timeout is ${have} ms and this flow needs ${need} ms. ` +
    `Add test.setTimeout(testTimeoutFor(MODEL_STEPS_IN_DEMO_FLOW)) as the ` +
    `first line of the test.`
  );
}
