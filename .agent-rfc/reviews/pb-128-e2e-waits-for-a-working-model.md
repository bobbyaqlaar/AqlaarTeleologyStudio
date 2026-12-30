# Review — pb-128-e2e-waits-for-a-working-model

Design: `.agent-rfc/designs/pb-128-e2e-waits-for-a-working-model.md`

**Files:** `apps/web/lib/testing/budgets.ts` (new),
`apps/web/lib/testing/budgets.test.ts` (new),
`apps/web/playwright.config.ts`,
`apps/web/e2e/lib/demo-recording-flow.ts`, `apps/web/e2e/lib/keycloak.ts`,
`apps/web/e2e/ask-show-and-tell.spec.ts`,
`apps/web/e2e/consultant-flow.spec.ts`, `apps/web/e2e/demo-script.spec.ts`,
`apps/web/e2e/process-actor-method.spec.ts`,
`apps/web/e2e/reality-scoped-edit.spec.ts`,
`apps/web/e2e/seed-promote.spec.ts`,
`docs/PRODUCT_BACKLOG.md`, `docs/PRODUCT_ARCHIVE.md`,
`.agent-rfc/fixtures/knowledge_graph.json`.

`apps/web/AGENTS.md` sends any code change here to a guide in
`node_modules/next/dist/docs/` first. Read:
`01-app/01-getting-started/05-server-and-client-components.md`. Nothing here is
a React component or a Next.js API: `budgets.ts` is plain functions and
`as const` numbers, imported by `playwright.config.ts` and by test files only.
No boundary moves and no app code changes.

**Scope widened once, before the edit, and here is why.** The sweep in half E
found two literals in `apps/web/e2e/lib/keycloak.ts:71-72`, which this record
did not originally cover. The record's scope was extended and the file named
rather than the sweep given an allowlist — an allowlisted budget is one nobody
can see, and `docs/review-levers.md`'s own a11y sweep says an entry that can
never match is a lie rather than insurance. The two specs that use that file
cannot run on this machine (Keycloak's port belongs to another project, per
§ Repo gates), so that change is name-only with identical numbers and is
verified by `tsc` alone. Said again in the Sign-off.

## Pass 1 — findings: 2

**Finding 1 — the sweep missed the idiom this change itself introduced.**
`budgets.test.ts`'s walk over `apps/web/e2e` looked for `timeout:\s*[0-9]`,
which does not match `test.setTimeout(900_000)` — and `test.setTimeout` is
exactly what half B adds to two specs. A literal typed there would have been
invisible to the one check that exists to see it. Widened to both forms, and
the mutation that types `test.setTimeout(900_000)` back into `demo-script`
fires.

**Finding 2 — the after-reading does not show the change working, and the
first draft of this record implied it did.** I ran `demo-script` before and
after. Before: **failed at 2.5m** on
`getByText(/Mapped .+ to thesaurus concept\./)` with `Timeout: 15000ms` — the
config's inherited default, which is the defect. After: **failed at 2.0m** on
`expect(getByText('Loading data model…')).toBeHidden()` with
`Timeout: 90000ms` — a budget this change **did not touch**. A different wall,
reached earlier.

Rather than raise that number until it passed, I read the run's trace. In
`0-trace.network` / `1-trace.network`:

| request | status | time |
|---------|--------|------|
| `POST /api/v1/gaps/{eng}/o2c/analyze` | 200 | **79.0s** |
| `GET /api/v1/engagements/{eng}/progress` (during it) | 200 | **40.8s** |
| the same `progress` GET moments earlier | 200 | 1.5–1.9s |
| a second `analyze`, and two later `progress` GETs | **-1** | never completed |

`gaps/analyze` calls `generate_json` (`services/api/gaps_router.py:25,229`), so
it is a model step. While one is in flight an unrelated read degrades by
roughly **25x**, and the ontology page's "Loading data model…" cannot clear
inside 90s because its three reads are queued behind it. PB-125 measured a
smaller version of this (a write at 3.0s idle, 6–12s with one model call in
flight); at `gaps/analyze`'s size it is an order of magnitude worse.

**That is the suite's real blocker, and it is not a budget.** Filed as
**PB-130**. What causes it — the event loop, the Postgres pool, Fuseki, or
ollama holding the machine's CPU — is **not established**, because nothing on
these paths emits a span (PB-103) and the trace is the only evidence. This
record does not claim otherwise and does not fit a number to a saturated
server.

So: PB-128 delivers what it scoped — the 15s default, the 120s model wait, the
thirty unnamed literals, the undersized test timeout — and those are verified
by unit tests and mutations. It does **not** make the journey green. Both
readings are in the Sign-off as measured, not as progress.

## Pass 2 — findings: 1

**Finding 3 — the guard was asserted by its wording only.** Half C's whole
point is that a caller who under-budgets finds out immediately instead of
dying inside a model call. `budgets.test.ts` tested
`describeMissingBudget`'s **text**; nothing showed the guard **fires**. A guard
that has never failed is a guard nobody has checked —
`guards-must-be-able-to-fail`.

Proved: `demo-script`'s `test.setTimeout(testTimeoutFor(MODEL_STEPS_IN_DEMO_FLOW))`
was temporarily changed to `testTimeoutFor(0)`, the spec run, and the file
restored and verified byte-identical by sha256. The run failed in **767ms**
with:

```
Error: this spec's timeout is 300000 ms and this flow needs 900000 ms.
Add test.setTimeout(testTimeoutFor(MODEL_STEPS_IN_DEMO_FLOW)) as the first line of the test.
```

Also checked and not findings:
- `runParallelConsultantDiscovery` contains no model wait (`:418-470` — three
  page loads and their headings), so it correctly gets no budget guard. Its
  failure in a full serial run was the config's 15s, which half B fixes.
- `describeModelWait(step, MODEL_STEP)` and `toBeVisible({ timeout: MODEL_STEP })`
  reference the same constant at both call sites, so the message cannot quote a
  budget that was not armed — the drift PB-125's Pass 1 found in its own code.
- `UI_SETTLE`, `API_WRITE` and `BASELINE_LOAD` are asserted equal to the
  suite's existing numbers, so a later slice cannot relax them quietly while
  claiming to be "fixing e2e timeouts".
- `MEASURED_SLOWEST_MODEL_MS` is pinned to `206_200` by a test, so shrinking
  the measurement to make `MODEL_STEP` look generous fails rather than passes.
  Both the budget and the measurement have a mutation.
- The `-1` statuses in the trace are Playwright for "never completed", as in
  PB-125; they are requests the closing context aborted, not errors the server
  returned.

## Pass 3 — findings: 0

Re-read the diff against the levers doc after Pass 1 and Pass 2 landed, and
re-measured the three web gates and `kg check` after the last edit rather than
before it. Nothing new.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — thirty bare literals across nine files became five named constants in one module; `playwright.config.ts` and eight e2e files read it instead of each carrying numbers, and a test sweeps for a relapse in both forms (`timeout: <n>` and `setTimeout(<n>)`). The four concept-flow budgets and the SSO one are the only places a wait length is written down.
Group 2 · Quality / safety            [x] checked — test-only code; no app behaviour, no route, no credential, no endpoint. `playwright.config.ts`'s `env` blocks were not reopened, so PB-118's endpoints and PB-119's credentials stay exactly where they are. The one file outside the original scope was added to the record BEFORE being edited, and the change there is name-only with identical numbers.
Group 3 · Architecture / hygiene      [x] checked — two things surfaced and filed rather than folded in: PB-130 (one model call degrades an unrelated read ~25x — the measured reason the journey still cannot finish) and PB-129 (a deterministic stub for e2e, which is a trade for the owner and would remove the symptom without answering PB-130). P3 is a gap against PB-103, and it is the reason these budgets had to be set from two stopwatch readings rather than a percentile.
Group 4 · Process                     [x] checked — design before code, all 14 pillars answered, every path checked with `pg._any(path, pg.design_scope(text))`, staged by explicit path. The scope widening is recorded with its reason, and the after-reading is reported as a different failure rather than as a fix.
Group 5 · Intuitive UI                [x] n/a — no screen and no control. The only human-facing text is a test failure message, and it exists so that a model wait stops reporting itself as a missing element.
Group 6 · Signal integrity            [x] checked — 46 mutations, all fired, none survived: 36 assertion-side, each made to demand something FALSE, and 10 source-side (MODEL_STEP back to 120s; the measurement shrunk to flatter it; the journey overhead dropped from the derivation; the step-count guard removed; the model wait reverted to Playwright's "element(s) not found" wording; the demo flow's step count understated; the config reverted to each of its two literals; and a literal typed back into a spec in both `timeout:` and `setTimeout(` form). Each confirmed to have changed the file by hash first and restored after.
Group 7 · Auth & session integrity    [x] n/a — no cookie, header, token or scope is read or written. `e2e/lib/keycloak.ts` changed only in how two of its waits are spelled.

Tests added:           apps/web/lib/testing/budgets.test.ts — eleven: every budget a positive integer; the ordering from UI settle up to model step; the model budget covering the measured 206.2s with 20% headroom AND the measurement itself pinned; the UI, write and baseline budgets asserted UNCHANGED so a later slice cannot relax them under cover of this one; the test timeout derived for 0, 1 and 2 model steps and monotonic; a negative, fractional or NaN step count refused; the demo flow's step count and its 900s result; the model-wait message naming the step, the model and the budget and never saying "element"; the missing-budget message naming both numbers, `test.setTimeout` and `testTimeoutFor`; the config asserted to IMPORT the module and keep neither of its old literals; and a walk over every `.ts` under `apps/web/e2e` asserting no bare budget remains, with a floor on the file count so a broken walk reads as broken.
Mutation-checked:      yes — 46, all fired. See Group 6.
Gates run:             2026-12-12 on d4747e0 + this change.
                       ci-web.yml's three steps, with BOTH .next/dev/types and
                       .next-sso-required cleared first (PB-120):
                         Unit (npm test)                 254 pass, 0 fail   exit 0  (243 before)
                         Type errors do not increase     38  / baseline 38  exit 0
                         Lint errors do not increase     14  / baseline 543 exit 0
                       bash .githooks/process-gate kg check                 ✅ 442 files, 185 guardrails, 116 edges
                       API suite: NOT re-run, and not skipped by accident — this commit changes no
                         file under services/**, so it cannot move. It read 468 passed on d4747e0.
                       ruff: nothing to run; no Python file in this commit.
                       npx playwright test e2e/demo-script.spec.ts --project=chromium --workers=1
                         BEFORE: 1 failed (2.5m) — getByText(/Mapped .+ to thesaurus concept\./),
                                 Timeout: 15000ms, the config's inherited default
                         AFTER:  1 failed (2.0m) — getByText('Loading data model…') still visible,
                                 Timeout: 90000ms, a budget this change did NOT touch
                         The after-run's trace is PB-130: gaps/analyze 79.0s (it calls generate_json),
                         and a plain progress GET 40.8s during it against 1.5–1.9s idle.
                       the budget guard, proved rather than assumed: demo-script temporarily set to
                         testTimeoutFor(0), run, and restored byte-identical by sha256 — failed in
                         767ms with the message naming the line to add.
                       measurements this record's numbers come from, taken 2026-12-12 against the
                         running stack with OTS_LLM_PROVIDER=ollama and qwen3:4b:
                         POST /agents/{eng}/draft-initiatives    200 in 206.2s, source heuristic+ollama
                         POST /agents/{eng}/o2c/draft-teleology  422 (body required) — not measured
                         POST /agents/{eng}/o2c/bridge-gaps      409 "Add a goal before bridging gaps."
                         POST /agents/{eng}/o2c/draft-process-tags 409 "Load the stream baseline…"
                         The last three are preconditions on the engagement used, NOT latency readings,
                         and are reported as such.
Fixtures re-pinned:    .agent-rfc/fixtures/knowledge_graph.json — rebuilt for the two new files (439 → 442 tracked, 183 → 185 guardrails). apps/web/ci-baseline.json unchanged: tsc 38, eslint 14 against a committed 543 that PB-120 owns.
Not done, declared:    PB-130 — one model call degrades unrelated requests ~25x. This is why the e2e journey still cannot finish, and no budget fixes it. Cause not established; nothing on these paths emits a span.
                       PB-129 — the e2e suite waits on a real model at ~200s a step. A deterministic stub is the obvious answer and is a trade, not a tidy-up: the e2e suite is currently the only place the real generate_json path runs against a live daemon.
                       The full serial chromium suite was NOT re-run. With MODEL_STEP at 300s and two specs on a 900s budget its worst case is far longer than the 12.4m PB-124 measured, and PB-130 means the extra time would buy a failure at a known wall. The one spec with a before-reading was run both ways and both readings are above.
                       The two SSO specs could not be run: Keycloak's port is held by another project. `e2e/lib/keycloak.ts`'s change is name-only, numbers identical, `tsc`-verified only.
                       PB-103 — no model call emits a span, so MODEL_STEP is two stopwatch readings on one machine rather than a percentile. The module says so in the constant's own comment.
Known red, declared:   e2e demo-script — fails, before and after, at different walls; the after-wall is PB-130 and is measured.
                       e2e reality-scoped-edit — PB-127's review measured it failing with and without that change; PB-047 / PB-048 own it.
GitHub Actions:        has still executed nothing on this main; unpushed, and nothing was pushed.
```

## Pass 4 — findings: 0

Scope: PB-105 against this design, by reading the change in `demo-recording-flow.ts`, and the new `handoff.spec.ts`. The sign-off above is for this design's own work and is not repeated.

No budget changed. The new spec names its waits `API_WRITE` and `UI_SETTLE`; no number is written as a timeout.

Run for this pass on 2026-12-30: `npm test` 304 passed, `tsc --noEmit` 0. The browser suite was not rerun for this pass; PB-105's own run was 66 passed. Not checked by CI.
