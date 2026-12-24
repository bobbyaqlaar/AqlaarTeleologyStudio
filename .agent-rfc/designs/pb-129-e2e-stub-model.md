---
status: active
scope:
  - services/api/llm.py
  - services/api/llm_stub.py
  - services/api/auth.py
  - services/api/main.py
  - services/api/agents_router.py
  - services/api/gaps_router.py
  - services/api/tests/conftest.py
  - services/api/tests/test_llm_provider.py
  - services/api/tests/test_llm_stub.py
  - services/api/tests/test_llm_live_ollama.py
  - apps/web/playwright.config.ts
  - apps/web/lib/ai/model-source.ts
  - apps/web/lib/ai/model-source.test.ts
  - apps/web/lib/testing/budgets.ts
  - apps/web/lib/testing/budgets.test.ts
  - apps/web/e2e/lib/demo-recording-flow.ts
  - apps/web/e2e/demo-script.spec.ts
  - apps/web/e2e/consultant-flow.spec.ts
  - .env.example
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/review-levers.md
  - docs/OPERATIONS.md
  - docs/SPECS.md
  - docs/UserManual.md
  - docs/manual-test-script.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/measurements/pb-129/**
---
# PB-129 — a stub model for the e2e suite, and one live test of the real one

## Problem

PB-124 moved every test surface to a local ollama model with no fallback, so no
run can bill a hosted call. The e2e suite therefore waits for real inference:
`draft-initiatives` **206.2s**, `draft-ontology-links` **195.3s**,
`gaps/analyze` **79.0s** (PB-128, PB-130). On this 8 GB host the 3.2 GB model
and the 4 GB Docker VM exhaust memory, and the journey has never finished.

Read in the code on `2cfef9e`:

- `llm.provider()` returns `"ollama"` for that exact string and `"hosted"` for
  **everything else**. `OTS_LLM_PROVIDER=stub` today selects the hosted, billed
  chain, and so does the typo `Ollama`.
- `generate_json` has **eight** callers, not seven: six in `agents_router.py`,
  one in `gaps_router.py`, and `services/ingest/industry_agent/refine.py`.
- Schema-valid is not enough. `draft-process-tags` drops a `taskId` it did not
  list; `draft-ontology-links` drops unknown class, step and candidate URIs;
  `draft-bpmn-edits` drops unknown ids, and everything but `rename` on a
  non-linear map; `normalize_initiative_item` drops an initiative with fewer
  than two loaded streams, and a name equal to a heuristic one. A fixed answer
  gives **zero** results on all four, and the screen then says "0" for the
  wrong reason.
- `OTS_AUTH_MODE=off` is already refused at startup outside the named dev
  profiles (`auth._DEV_PROFILES`); nothing equivalent guards the provider.

**The owner's decision (2026-12-20):** a deterministic stub for e2e
(`OTS_LLM_PROVIDER=stub`) plus one narrow live test of the real ollama path.

## Approach

1. **`services/api/llm_stub.py`, new.** `answer(system, user, schema) -> dict`,
   pure and deterministic. It recognises the caller by the schema's shape and
   builds the reply from the **ids and labels in that caller's own prompt**.
   - Every free-text field starts with `[stub]`, so a drafted row left in a
     database can never be taken for a model's opinion.
   - It **raises** when the schema is not one it knows, or when the prompt does
     not hold the lines it reads. A reworded prompt is then a 502 naming the
     stub, not an empty list. An empty list is returned only where the prompt
     itself says there is nothing to link.
   - Step names in the alignment prompt are joined with `", "` and some names
     contain a comma (`Pricing, Discounting, …`). The stub quotes a piece only
     when it and both its neighbours look like whole names. (First written as
     "only when the split count equals the stated step count": that dropped
     every O2C step on telecom, so two assertions failed and it was replaced.)
   - `refine.py` is not served: its schema is refused, `LlmUnavailable`
     follows, and it keeps its heuristic draft with a logged warning, as with
     any unavailable model. Nothing in e2e reaches it.
2. **`llm.provider()` accepts four spellings and refuses the rest.** Unset or
   empty and `hosted` → hosted; `ollama`; `stub`; anything else raises
   `ProviderRefused`, a subclass of `LlmUnavailable`. A typo can no longer mean
   "billed" any more than it can mean "local".
3. **The stub is refused outside a named dev profile.** `provider()` raises when
   it is `stub` and `ENVIRONMENT` is not one of `auth._DEV_PROFILES`, the same
   fail-closed list that guards `OTS_AUTH_MODE=off` (unset is refused). The list
   stays in `auth.py`, behind one function both guards call. `main.lifespan`
   calls `provider()` so a misconfigured deployment **does not start**; every
   `generate_json` call checks again.
4. **No path from the stub to a hosted model.** It is a branch that returns or
   raises before the hosted code, tested with recorders as PB-124's was.
5. **On screen it reads as `stub`**: `(stub)`, `heuristic+stub`. `MODEL_PROVIDERS`
   gains `"stub"`. No screen text is reworded, because the e2e must read the
   sentence a user reads. The two journey assertions require `(stub)`, so a
   reused API on a real or hosted model fails the step and says so.
6. **Both e2e API webServers set `stub`.** `conftest.py` and CI's pytest step
   stay on `ollama`.
7. **One live test**, `test_llm_live_ollama.py`: real app, real daemon,
   `draft-process-tags` on a small map; asserts `source == "ollama"` and that
   the tagged ids are the map's own. Opt-in with `OTS_LIVE_OLLAMA=1`:
   - unset: skipped, and the run's summary prints `LIVE OLLAMA TEST: NOT RUN`;
   - set: a stopped daemon or missing model **fails**, never skips.
8. **Budgets re-measured on the stub** before `MODEL_STEP` and its pin move
   together. The reading goes in `budgets.ts` and the review.

Not in this slice: `draft-teleology` is unreachable (its route decorator sits
on a helper since `82f3900`, so it demands a body). Filed as a backlog row; the
stub's teleology answer is tested through the function, not the route.

## Pillars

- P1 applies — owner-decided; this record precedes the code; every path checked with `pg._any(path, pg.design_scope(text))`.
- P2 applies — reuses `auth`'s profile list and `generate_json`'s one entry point; one new module, one new test helper; no package. Impact: `llm.py` is imported by `agents_router`, `gaps_router`, `refine.py` and tests; no caller's signature changes.
- P3 gap — PB-103. No LLM call emits a span; the stub adds none and does not widen the gap in production, where it cannot run.
- P4 applies — tests red first for provider refusal, the profile guard, each caller's non-empty result and the config pins; every new assertion mutated, sha256 before and after.
- P7 applies — no blocking call (the stub is string parsing, no I/O); no `any`; no model changes. The Playwright guide in `next/dist/docs` is read before the config edit.
- P8 n/a — emits no telemetry.
- P9 n/a — no orchestration.
- P10 gap — PB-103. The hosted path still bypasses the gateway; this change only removes ways to reach it by accident.
- P11 applies — the stub reads prompt text holding client step names and comments, by fixed line patterns; it executes nothing and copies only ids, labels and titles into fields the callers validate.
- P12 applies — no credential touched; the ollama URL comes from `endpoints.json`; error text names variables, never a key.
- P13 applies — pins changed on purpose: the near-miss assertion moves from "hosted" to "refused" (stricter); the webServer count moves from ollama to stub; the e2e's loss of real inference is replaced by the live test and stated where the suite is described.
- P14 applies — `MODEL_STEP`, its measured constant and `budgets.test.ts` are re-pinned in one commit from a recorded measurement; the knowledge graph is rebuilt.
- P15 applies — the live test names three states: NOT RUN, passed, FAILED. The stub names itself in every reply and every string.
- P16 applies — stub failure → `LlmUnavailable` → the caller's existing rung (502 with the cause, or heuristics plus a logged warning). It never reaches the hosted chain.

## Deviations

none

## Dependencies

none

## Levers

- `environment-parity` — e2e no longer runs the real model; the live test covers that path, and the docs say which run proves what.
- `test-that-cannot-fail` — a stub returning empty lists would pass schema checks; tests assert content through the real prompt builders and routes.
- `ambiguous-signals` — a skipped live test must not read as a pass.
- `one-catalog` — the dev-profile list stays in `auth.py`.
- `guards-must-be-able-to-fail` — the profile guard and the typo refusal are mutated.
- `docs-match-behaviour` — SPECS, OPERATIONS, UserManual, manual script and `.env.example` name the provider values.
