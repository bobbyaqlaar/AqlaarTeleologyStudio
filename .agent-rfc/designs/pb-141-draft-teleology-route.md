---
status: active
scope:
  - services/api/agents_router.py
  - services/api/tests/test_route_handlers.py
  - services/api/tests/test_llm_stub.py
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-141 — "Draft with AI" on Target State reaches a helper, not its handler

## Problem

`82f3900` (2026-11-23) inserted `_draft_context_industry` between
`@router.post("/{engagement_id}/{stream_type}/draft-teleology")` and
`draft_teleology` (`services/api/agents_router.py:189-208`). A decorator binds
the next function, so the route serves the helper:

- `POST /api/v1/agents/{eng}/o2c/draft-teleology` → `422 {"loc":["body"],
  "msg":"Field required"}` for everyone; `teleology-workspace.tsx::
  handleDraftWithAi` calls it, so the button always ends in an error.
- OpenAPI names `_draft_context_industry` as the operation.
- **The route also lost its role check.** `ConsultantDep` is a parameter of
  `draft_teleology`; the helper has none, so only the router's membership gate
  stood in front of it. Nothing leaked, because the call failed validation, but
  a stakeholder was told "Field required" where 403 is the answer.

**Why nothing caught it.** `test_step4_target_state.py` tests the helper as a
function, `test_llm_stub.py` calls `draft_teleology` as a function, and no test
goes through the route. ruff and the type checkers accept a decorated helper.

**Siblings, measured on `146cc00`:** every route of all 16 routers `main`
includes was listed (90 routes, plus `/health` = the 91 operations in OpenAPI).
Exactly one is bound to the wrong function: this one.

## Approach

1. **Move the helper above the decorator.** No other change to the router.
2. **Move the existing teleology test onto the route**
   (`test_a_teleology_draft_covers_the_stream_and_each_unit`): 200, `source`,
   the function units, and the rows then read back through
   `GET /api/v1/teleology/{eng}`, since a reply alone does not show a write.
   Add the refusal: a stakeholder who **is** a participant gets 403.
3. **`test_route_handlers.py`, new, for the class of bug.** No database, no
   network: it reads the routers `main` imports.
   - *Agent routes:* the handler's name is the path's last segment with `-` as
     `_` (`/draft-teleology` → `draft_teleology`). All eight follow it today, so
     the rule needs no table to maintain.
   - *Every router:* names elsewhere do not follow the path, so three checks a
     helper fails: its name is not private; it declares every `{parameter}` in
     its path; its return annotation, where it has one, is the route's
     `response_model`. All 90 pass once the helper moves.
   - *The sweep names its scope:* the routes it read, plus those declared on the
     app, must equal the operations in the OpenAPI document. A router the sweep
     cannot see is then a failure, not a silent pass.
   - *It can fail:* each check is run against a planted router with the bug.
4. **The button, in a browser**, on `OTS_LLM_PROVIDER=stub`.

**Seen while reading, measured in this slice, not fixed here.** Since `029ec30`
(PB-090) `objectives` is the source of truth and `goals` its projection, but
`draft_teleology` writes `goals` only. On a row that already has objectives the
drafted goals would not be on the screen. What a draft should do to objectives a
consultant measured is a product decision; it gets its own backlog row.

## Pillars

- P1 applies — this record precedes the code; every path checked with `pg._any(path, pg.design_scope(text))`.
- P2 applies — one function moves, one test file is added. No existing test sweeps routes (searched `.routes`, `APIRoute`, `openapi()` in `services/api`). `agents_router` is imported by `main` and tests; the helper keeps its name, so `test_step4_target_state.py` is unaffected.
- P3 gap — PB-103. The drafting call emits no span; this makes an existing path reachable again and adds none.
- P4 applies — red through the real route and in the sweep before the move, green after; every new assertion mutated, hash before and after.
- P7 applies — the handler is async, its DB work is already in `asyncio.to_thread` (PB-132), its reply is a Pydantic V2 model.
- P8 n/a — emits no telemetry.
- P9 n/a — no orchestration.
- P10 gap — PB-103. `draft_teleology` calls `llm.generate_json`, which has no gateway. The fix makes that call reachable by a consultant again; it is the call the button was built to make.
- P11 applies — no new input: step names and comments already go to the prompt as data, the reply is held to `DRAFT_SCHEMA`, and rows land as `draft` for a person to approve.
- P12 n/a — no credential read or written.
- P13 applies — no check is weakened. The route regains `ConsultantDep`; the moved test asserts more than it did.
- P14 applies — the knowledge graph is rebuilt; no other fixture pins the handler or the OpenAPI document.
- P15 applies — the sweep fails when it read fewer routes than the API serves, so "no offenders" cannot mean "nothing read".
- P16 n/a — no fallback added; an unavailable model is still a 502 the button shows as "Drafting failed".

## Deviations

none

## Dependencies

none

## Levers

- `implemented-not-invoked` — the handler existed, was tested, and nothing served it.
- `test-the-contract` — the test moves from the function to the route.
- `grep-for-siblings`, `fix-the-class-not-the-case` — all 16 routers swept, and held by a test.
- `consistent-auth-gates` — the refusal is asserted for a participant, so it is the role check that answers and not the membership gate.
- `test-that-cannot-fail` — the sweep is counted against OpenAPI and run on planted bugs.
- `backlog-discipline` — the goals/objectives drift is filed, not folded in.
