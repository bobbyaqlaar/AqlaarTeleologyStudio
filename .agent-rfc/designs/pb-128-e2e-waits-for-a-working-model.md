---
status: active
scope:
  - apps/web/lib/testing/budgets.ts
  - apps/web/lib/testing/budgets.test.ts
  - apps/web/e2e/lib/demo-recording-flow.ts
  - apps/web/e2e/lib/keycloak.ts
  - apps/web/e2e/ask-show-and-tell.spec.ts
  - apps/web/e2e/consultant-flow.spec.ts
  - apps/web/e2e/demo-script.spec.ts
  - apps/web/e2e/process-actor-method.spec.ts
  - apps/web/e2e/reality-scoped-edit.spec.ts
  - apps/web/e2e/seed-promote.spec.ts
  - apps/web/playwright.config.ts
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
---
# PB-128 — the e2e waits were written against a model that failed instantly

## Problem

Every wait in `apps/web/e2e` was set when the LLM had no credit and failed in
milliseconds. PB-124 put the suite on a local model that **succeeds slowly**,
and the budgets were never re-derived. Two of them are now smaller than the
thing they wait for, and the test timeout is smaller than the sum of the steps
inside it.

**Measured, 2026-12-12, against the running stack with `OTS_LLM_PROVIDER=ollama`
and `qwen3:4b`:**

| what | measured | asserted with |
|------|----------|---------------|
| `POST /api/v1/agents/{eng}/draft-initiatives` | **206.2s**, `200`, `source: heuristic+ollama` | `120_000` (`demo-recording-flow.ts:335`) |
| `POST /api/v1/agents/{eng}/{stream}/draft-ontology-links` | **195.3s**, `200` (PB-124) | no explicit budget — the page's own load path |
| one ordinary API write, idle | 3.0s (PB-125) | `30_000` |
| the same write with one model call in flight | 6–12s (PB-125) | `30_000` |

So `demo-script` waits **120 seconds** for a step that takes **206**, and does
it **twice** (`:327` solution options, `:335` initiative candidates) inside a
per-test timeout of **300 seconds** — a budget one such step nearly exhausts on
its own. No arrangement of the product makes that pass.

**And the numbers say nothing about what they are for.** Thirty waits carry a
literal: **twenty-one** `30_000`, two `90_000`, two `120_000`, three `60_000`,
one `15_000`, spread over the shared helper and five specs, with no name
distinguishing "a screen is rendering" from "Fuseki is loading a baseline" from
"a language model is writing". Nothing records why any of them is that number,
so nobody can tell a budget that was measured from one that was typed.

**The quiet one: the global.** `playwright.config.ts:26` sets
`expect: { timeout: 15_000 }`, which every assertion that does not name its own
budget inherits — and most do not. `consultant-parallel-discovery` passes alone
in 1.5m and fails in a full serial run; its flow (`demo-recording-flow.ts:
420-470`) contains **no** model step, so what bites it is 15 seconds of
contention headroom, not the model.

**Not a budget problem, and this record does not pretend otherwise.**
`consultant-flow` and `demo-script` were last seen failing on a **disabled**
"Bridge gaps with AI" button, dying at the test timeout rather than at any
assertion. Measured directly: that endpoint answers `409`
`{"detail":"Add a goal before bridging gaps."}`. That is a precondition the
journey has not met, not a wait that is too short, and no timeout change can
fix it. It is reported here and filed, not absorbed.

## Approach

**A — name every budget by what is being waited for, in one place.
`apps/web/lib/testing/budgets.ts` (new).**

Four budgets, each carrying the measurement that set it:

- `UI_SETTLE` (30s) — a screen rendering from state already loaded. **Unchanged
  from today's literal**, because no measurement asks for more.
- `API_WRITE` (30s) — one API write and its echo. **Also unchanged**: PB-125
  measured 3.0s idle and 6–12s under a concurrent model call, so 30s is already
  2.5x the contended reading. Relaxing it on no evidence is how a budget stops
  meaning anything.
- `BASELINE_LOAD` (90s) — a stream baseline into Fuseki. Unchanged; it is
  today's maximum for that wait.
- `SSO_CALLBACK` (15s) — the OIDC redirect back from Keycloak. Unchanged, and
  **added to this record's scope after the sweep in half E found it**:
  `e2e/lib/keycloak.ts:71-72` carried the last two literals. Naming them keeps
  the sweep free of an allowlist, which is the stronger position — an
  allowlisted file is a budget nobody can see. The two specs that use it cannot
  be run on this machine (Keycloak's port is held by another project, per
  `docs/review-levers.md` § Repo gates), so the change there is name-only, the
  numbers are identical, and only `tsc` verifies it. The review says so.
- `MODEL_STEP` (300s) — anything whose answer comes from the local model.
  **This is the one that changes**, from 120s, against measurements of 206.2s
  and 195.3s. 300s is ~1.45x the slowest reading.

The module lives under `apps/web/lib/testing/` rather than `e2e/lib/` for one
reason: `npm test` globs `lib/**/*.test.ts` (`package.json:10`), so a module
there can be unit-tested and an `e2e/lib/` one cannot. `e2e/lib/
demo-recording-flow.ts:3` already imports `../../lib/config/endpoints`, so the
direction is the existing one.

**B — derive the test timeout instead of picking a round number.**

`testTimeoutFor(modelSteps)` = `modelSteps * MODEL_STEP + JOURNEY_OVERHEAD`,
where `JOURNEY_OVERHEAD` (300s) is the non-model journey's budget — the figure
the whole test runs on today, and which `consultant-parallel-discovery` walks
the same spine inside in 1.5m.

`playwright.config.ts` keeps `testTimeoutFor(0)`, so a spec with no model step
still **fails fast**. The two specs that call `runDemoRecordingFlow` raise their
own with `test.setTimeout(testTimeoutFor(MODEL_STEPS_IN_DEMO_FLOW))`. A blanket
900s would hide every other spec's hang, which is the opposite of the point.

**C — a spec that forgets cannot discover it halfway through an AI step.**

`runDemoRecordingFlow` asserts its own budget on entry: if
`test.info().timeout` is less than `testTimeoutFor(MODEL_STEPS_IN_DEMO_FLOW)`
it fails immediately, naming the line to add. Otherwise a third caller of that
helper would inherit 300s and die inside a model call at a point that looks
like a product defect — which is exactly the misreading that cost a previous
session a wrong diagnosis. `guards-must-be-able-to-fail`.

**E — the module is the only place a budget is set, and a test sweeps for it.**

`budgets.test.ts` reads `playwright.config.ts` and asserts it imports the
module and uses `testTimeoutFor(0)` and `UI_SETTLE` rather than its own copies,
and walks every `.ts` under `apps/web/e2e` asserting **no** bare `timeout: <n>`
remains, with a floor on the file count so a broken walk reads as broken rather
than as clean. Without this, naming the budgets is a convention and the next
literal typed in is invisible.

**D — a model wait that expires must say it was a model wait.**

Playwright's timeout message is "element(s) not found", which reads as a UI
defect. Each model wait gets a message naming the step and its budget, so the
failure says "the model did not answer within 300s" rather than leaving the
reader to find out.

**What this is NOT.** Raising a budget makes a slower product pass, so only the
model budget moves, only against a recorded measurement, and the measurement is
pinned by a test: lower `MODEL_STEP` below the slowest reading and the unit
suite fails. The UI and write budgets stay where they are. No assertion's
content changes — not one `getBy…`, not one expected string.

**Declared, not decided: the e2e suite probably should not wait on a real model
at all.** A deterministic stub would satisfy PB-124's actual requirement (no
hosted, closed-weights call during tests) and turn a 206-second step into a
millisecond one. It would also stop the e2e suite being the only place the real
`generate_json` path is exercised end to end. That is a trade, not a tidy-up,
and it is the owner's call — filed as a backlog row rather than taken here.

## Pillars

- P1 applies — this record, every path checked with `pg._any(path, pg.design_scope(text))` before any edit, written after the measurements above and before any code.
- P2 applies — one new module and no new dependency; the budget module is imported the way `e2e/lib/demo-recording-flow.ts` already imports `lib/config/endpoints`. `node:test` + `node:assert` for its test, as every other `lib/**` test does.
- P3 gap — PB-103. The reason these budgets had to be measured with a stopwatch and `curl` is that no model call emits a span. With tracing, `MODEL_STEP` would come from a percentile rather than from the slowest of two readings on one machine.
- P4 applies — `budgets.test.ts` is written to fail first, both readings recorded in the review; every assertion is mutated and each mutation confirmed to have changed the file before the run. The e2e suite itself is run before and after, serially, and both readings recorded.
- P7 applies — TypeScript with no `any`; the module is plain functions and `as const` numbers, no React and no `next/*` import, so it loads in `tsx --test` and in Playwright alike.
- P8 n/a — emits no telemetry and reads no `OTEL_EXPORTER_OTLP_*`.
- P9 n/a — adds no orchestration.
- P10 n/a — calls no LLM. It waits for one, which is the whole subject, but the routing is PB-124's and is untouched.
- P11 n/a — reads no untrusted content. The budgets are integers in source.
- P12 n/a — touches no credential. `playwright.config.ts`'s `env` blocks are not reopened; PB-118 and PB-119 keep the endpoints and credentials where they are.
- P13 applies — this is the pillar with teeth here. Raising a timeout weakens a check, so exactly one budget moves, it moves against a recorded measurement, and the measurement is pinned: `MEASURED_SLOWEST_MODEL_MS` is a named constant and a test asserts `MODEL_STEP` covers it. A later "just bump it" fails that test instead of passing quietly. The config's own timeout is derived from the budgets rather than being a second, independent number.
- P14 applies — makes no fixture or golden stale. `apps/web/ci-baseline.json` is a count ratchet; the review records both counts after the change. The e2e suite is in no CI job (`docs/review-levers.md` § Repo gates, E2E row), so no pipeline duration changes.
- P15 applies — half D. A bare Playwright timeout on a model wait reads as "the element never appeared", and a previous session acted on that reading. Each model wait now names itself and its budget when it expires.
- P16 applies — half C. When a spec's own timeout cannot cover the model steps the helper is about to take, control goes to an immediate, explicit failure naming the line to add, rather than into a model call it cannot finish.

## Deviations

none

## Dependencies

none

## Levers

- `declared-vs-enforced` — thirty literals with no name and no recorded reason were a declaration that the suite had budgets. They are now named, derived, and one of them is pinned to a measurement.
- `gate-integrity` — only the budget that measurement demands is raised; the UI and write budgets stay. The new unit test fails if `MODEL_STEP` is lowered below the slowest recorded reading, so the pin cannot be removed quietly.
- `guards-must-be-able-to-fail` — the helper's entry check, and the test that `playwright.config.ts` uses `testTimeoutFor(0)` rather than a number typed beside it.
- `failure-is-not-a-result` — a model wait that expires says so instead of reporting a missing element.
- `single-source-of-truth` — one module owns the budgets; `playwright.config.ts` and six specs read it instead of each carrying literals.
- `no-copy-paste` — twenty-one copies of `30_000` become one name.
- `fixture-truth` — `MEASURED_SLOWEST_MODEL_MS` records where the number came from, with its date, endpoint and model, so the next person can re-measure rather than guess.
- `test-that-cannot-fail` — a budget test that only asserted "these are numbers" would be one of these. The assertions are the ordering, the measurement pin, and the config's derivation, each of which fails on a real mistake.
- `small-verified-slices` — the disabled "Bridge gaps with AI" precondition is a separate defect with its own measurement (`409 Add a goal before bridging gaps`), filed rather than folded in.
