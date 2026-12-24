/**
 * PB-128 — how long an e2e wait is allowed to take, and why.
 *
 * Every budget in `apps/web/e2e` was a bare literal, set when the LLM had no
 * credit and failed in milliseconds. PB-124 put the suite on a local model
 * that succeeds SLOWLY, and nothing was re-derived: `demo-script` waited 120s
 * for a step measured at 206.2s, twice, inside a 300s test timeout.
 *
 * PB-129 took the model out of the suite (`OTS_LLM_PROVIDER=stub`), so
 * `MODEL_STEP`, raised to 300s for real inference, came back down to 30s.
 *
 * Each constant below says what it waits for and what measurement set it.
 * Raising a budget makes a slower product pass. `budgets.test.ts` fails if one
 * moves away from its measurement, in either direction.
 */

/**
 * The slowest AI step the suite waits on, in ms, measured on the stub.
 *
 * Read from the browser's network records of three journeys on 2026-12-25, on
 * the owner's 8 GB machine with 8 GB of swap in use: `bridge-gaps` **2.53s**,
 * 2.31s, 0.87s; `draft-initiatives` 2.33s, 0.59s, 0.57s. On `qwen3:4b` the
 * latter was **206.2s** (PB-128).
 *
 * It is six readings on one machine, not a percentile. Re-measure rather than
 * guess, and move `MODEL_STEP` with it.
 */
export const MEASURED_SLOWEST_MODEL_MS = 2_530;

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
 * A drafting agent's reply. With no inference in it, it is an API write like
 * any other, so it gets the same budget (PB-129). Twelve times the slowest
 * reading looks generous, but both steps first compute the alignment report,
 * and a plain `GET /alignment` took 12.36s in the same runs.
 */
export const MODEL_STEP = API_WRITE;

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
 * What an AI wait says when it expires.
 *
 * Playwright's own message is "element(s) not found", which reads as a UI
 * defect — a previous session read it that way and went looking for one. This
 * names the step and the budget instead.
 */
export function describeModelWait(step: string, budgetMs: number): string {
  return (
    `no ${step} from "(stub)" within ${seconds(budgetMs)} (MODEL_STEP); ` +
    `slowest measured: ${seconds(MEASURED_SLOWEST_MODEL_MS)}. If an API was ` +
    `already listening on the e2e port, Playwright reused it, model and all.`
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
