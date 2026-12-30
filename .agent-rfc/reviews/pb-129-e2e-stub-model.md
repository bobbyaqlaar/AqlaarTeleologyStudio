# Review — pb-129-e2e-stub-model

Design: `.agent-rfc/designs/pb-129-e2e-stub-model.md`

**Files:** `services/api/llm_stub.py` (new), `llm.py`, `auth.py`, `main.py`,
`agents_router.py` and `gaps_router.py` (comments only), four test files
(`test_llm_stub.py` and `test_llm_live_ollama.py` new), `apps/web/playwright.config.ts`,
`lib/ai/model-source.ts`, `lib/testing/budgets.ts`, their tests, three e2e files,
`.env.example`, eight docs, `handoff.md`, `.agent-rfc/measurements/pb-129/`, the
knowledge-graph fixture.

Every gated path was checked with `pg._any(path, pg.design_scope(text))`; all in
scope. The scope was widened once, before the edit, by
`.agent-rfc/measurements/pb-129/**`. Next guide read, as `apps/web/AGENTS.md`
asks: `node_modules/next/dist/docs/01-app/02-guides/testing/playwright.md`
(next@16.2.9).

## Measurements

**Red first.** `test_llm_provider.py` before the code: 20 failed, 10 passed.
`OTS_LLM_PROVIDER=stub`, and the typo `Ollama`, reached the hosted recorders.
`budgets.test.ts` before the budget change: 5 failed, 7 passed.

**The e2e journey on the stub** (8 GB host, `--workers=1`, trace on, 2026-12-25):

| Run | Result |
|-----|--------|
| 1 · `consultant-flow` | Past the ontology page, where it used to stop, in ~20s. Then hung on a disabled "Bridge gaps with AI": Gap Analysis opens on C2M and the objective is on O2C. A gap in the test helper, fixed here |
| 2 · both demo specs | Every AI step passes. Both fail at the Review step after 2.3 and 2.0 min: 4 ticks expected, 2 found (PB-142) |
| 3 · probe, tick count changed locally, then restored by hash | Next stop: the stakeholder's approval answers 404, not a participant (PB-142). The PDF and audit steps after it are **unmeasured** |
| 4 · the whole `chromium` project, final code | **4 passed, 4 failed in 5.5 min.** Passed: `ask-show-and-tell`, `consultant-parallel-discovery`, `process-actor-method`, `seed-promote`. Failed: `consultant-flow` and `demo-script` (tick count), `p0-scope-gates` (404, expected 403), `reality-scoped-edit:122` (404, expected 200) |

The earlier record for this project, serial, was also 4 passed and 4 failed, so
**the count did not move; the distance did.** The two demo specs now clear every
AI step, which they never had. The last two failures were reproduced outside
Playwright: the same call answers 404 for a stakeholder who is
not a participant, and the 403 the spec expects once they are added.

**AI steps, API time, three journeys** (`.agent-rfc/measurements/pb-129/readings.jsonl`):

| Call | Stub | qwen3:4b, 2026-12-12 |
|------|------|------|
| `bridge-gaps` | 0.87 / **2.53** / 2.31s | never reached |
| `draft-initiatives` | 2.33 / 0.59 / 0.57s | 206.2s |
| `gaps/analyze` | 0.07–3.93s | 79.0s |
| `draft-ontology-links` (not awaited) | 3.58–28.98s | 195.3s |

The last one's time is Fuseki's thesaurus searches; the stub does no I/O.
`MODEL_STEP` follows from 2.53s: 300s → 30s (`API_WRITE`).

**The live test** passed against the real daemon and `qwen3:4b`, 58s in all.

**Not measured:** the `sso-required` project (Keycloak was not up), CI, and a
default-worker run.

## Pass 1 — findings: 8

Scope: the whole diff, all seven groups.

1. **`test-the-contract`: a fixed answer would have been silently empty.** Four
   routes drop a reply whose ids do not match their prompt. The stub reads the
   ids; its tests go through the real routes and assert content.
2. **`grep-for-siblings`: the comma rule was wrong.** The design's first rule
   quoted no O2C step at all on telecom. Replaced by the neighbour rule and
   swept over every shipped baseline (65 files, 76 names with a comma).
3. **`environment-parity`: the bug under the task.** Any unknown provider meant
   "hosted, billed". Refused now, at startup and on every call.
4. **`test-that-cannot-fail`: a hang with no name.** The journey clicked a
   disabled button until the whole test timed out. It now picks O2C and asserts
   the button is enabled, within 30s.
5. **`ambiguous-signals`: `4 initiative(s)` could be `0`.** Both banner
   assertions now demand a count of at least one and the source `(stub)`.
6. **`implemented-not-invoked`: found, not fixed.** The `draft-teleology` route
   is bound to a helper; measured 422. Filed as **PB-141**.
7. **`fixture-truth`: found, not fixed.** The Review step's assertions and two
   other specs predate the membership gate. Filed as **PB-142**.
8. **`docs-match-behaviour`.** `docs/manual-test-script.md` promised "5+ passed"
   and `docs/review-levers.md` blamed PB-130 for the red suite. Both rewritten
   from run 4.

## Pass 2 — findings: 3

Scope: every new assertion, by mutation. The harness edits private copies of the
tree, confirms each edit by sha256, restores it, and counts only failures an
unmutated control run does not have.

First run: 66 mutations, 62 fired. The four that did not:

1. **S22, S40: `test_bpmn_edits_are_applicable` passed without a rename.** The
   route drops a proposal with a false id, and the `add` alone changed the map.
   The test now demands `["rename", "add"]`, each marked `[stub]`.
2. **S32b: an unreadable alignment prompt was refused by luck**, through an
   `IndexError`. The test now demands the stub's own reason.
3. **S33: an unknown schema answered with `{}` was caught by a later check.** The
   test now demands the stub's own refusal.

Re-run: all four fire, with two controls beside them. **66 of 66.**

| Group | Mutations | Fired |
|-------|-----------|-------|
| Provider choice, profile guard, startup check, no fallback (S1–S11) | 12 | 12 |
| Each drafting answer: ids, marks, counts, steps, determinism, refusals (S12–S41) | 31 | 31 |
| The tests' own schema checker (T1, T2) | 2 | 2 |
| Skip / pass / fail wording and the opt-in (C1–C5, V1, V2) | 7 | 7 |
| `webServer` entries, budgets, messages, web provider list (W1–W14) | 14 | 14 |

**The live test's own assertions**, against four fake daemons: valid ids pass; an
empty list, invented ids and a 500 each fail, and the last line reads `FAILED`.

**The e2e waits**, `demo-script`, the helper restored by sha256 after each:

| Mutation | Fired |
|----------|-------|
| Demand `(ollama)`, as if a reused API ran a real model | in 30s: `no solution options from "(stub)" within 30s (MODEL_STEP) … If an API was already listening on the e2e port, Playwright reused it, model and all.` |
| Do not pick O2C | in 30s: `toBeEnabled() failed`, the button's own title reads "Add a goal before bridging gaps." |

## Pass 3 — findings: 1

1. **`docs-match-behaviour`: this pass's own prose.** The draft of the E2E row
   said no budget expired in run 4. The tick-count wait did expire; the count was
   wrong, not slow. Reworded to what was read.

## Pass 4 — findings: 0

Scope: the whole diff again, after the gates. No literal endpoint and no
credential value in any changed file; no path from `stub` to the hosted
functions; the owner's three files untouched and unstaged. Nothing found.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one dev-profile list behind `outside_dev_profile()`, used by both guards; one provider list, held equal to the web's by a test that parses `llm.py`.
Group 2 · Quality / safety            [x] checked — unknown providers refused; the stub refused outside a dev profile at startup and per call; no fallback from it.
Group 3 · Architecture / hygiene      [x] checked — one new module, no I/O, no package. The stub matches schemas by shape because importing them would be a cycle. SPECS, OPERATIONS, UserManual, `.env.example` and the manual script updated.
Group 4 · Process                     [x] checked — design first; tests red first; measured before the budget moved; staged by explicit path; not pushed.
Group 5 · Intuitive UI                [x] checked — no screen changed. `(stub)` and `heuristic+stub` show where a source is already shown.
Group 6 · Signal integrity            [x] checked — the live test says NOT RUN, passed or FAILED; every stub sentence names itself; the docs say a green e2e run proves nothing about a real model.
Group 7 · Auth & session integrity    [x] checked — `auth.py` gains a function; the off-mode refusal keeps its behaviour and its tests.

Tests added:           services/api/tests/test_llm_stub.py (20), test_llm_live_ollama.py (1, opt-in), test_llm_provider.py (+25 cases), apps/web/lib/testing/budgets.test.ts (+1), model-source.test.ts (1 case)
Mutation-checked:      yes — 66 in copies, 3 fake-daemon replies, 2 in the browser; all fired.
Fixtures re-pinned:    MODEL_STEP and its measured constant; the webServer provider pin; KG fixture rebuilt.
Gates run:             2026-12-25 on 2cfef9e + this change.
                         API  full suite: 541 passed, 1 skipped in 179.82s (496 before); last line "LIVE OLLAMA TEST: NOT RUN"
                         web  npm test: 272 passed (271 before)
                         tsc --noEmit: 37 (ratchet 37)   lint: 14 errors, 10 warnings (ratchet 14)
                         ruff 0.15.20  check: All checks passed!   format --check: 186 files already formatted
                         kg check: 455 files, 213 guardrails, 1,318 edges
                         e2e chromium, serial, on the stub: 4 passed, 4 failed (PB-142)
                         Not run: e2e sso-required; CI (nothing was pushed).
```

## Pass 5 — findings: 0

Scope: PB-105 against this design, by reading the change in `demo-recording-flow.ts`, `main.py`. The sign-off above is for this design's own work and is not repeated.

Neither change reaches the model or its provider. The handoff makes no model call.

Run for this pass on 2026-12-30: 16 API test files that guard these designs, 185 passed; ruff 0.15.20 check and format clean; `npm test` 304 passed, `tsc --noEmit` 0. The browser suite was not rerun for this pass; PB-105's own run was 66 passed. Not checked by CI.
