---
status: active
scope:
  - services/api/agents_router.py
  - services/api/alignment_router.py
  - services/api/connectors_router.py
  - services/api/engagements_router.py
  - services/api/gaps_router.py
  - services/api/ontology_router.py
  - services/api/process_model_router.py
  - services/api/reality_router.py
  - services/api/tests/test_event_loop_db.py
  - services/api/tests/test_agent_schedules.py
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-132 — synchronous database reads inside `async def` hold the event loop

## Problem

The API runs one event loop per worker. A synchronous DB call made directly
inside an `async def` stops **every** request on that worker until the call
returns. The repo already knows the remedy and uses it in places:
`get_progress`, `get_engagement`, `health`, the membership gate and
`get_generated_bpmn` all run their DB work in `asyncio.to_thread`. Many other
places do not.

**Inventory (2026-12-12, AST scan, not grep).** The scan counted a function
when an `async def` reaches the DB outside a nested function. "Reaches the DB"
means a call to `get_session()`, or to any sync function that reaches it
transitively, across modules: **54** such sync functions exist. The scan found
**28** async functions:

| group | functions | session held across an `await`? |
|-------|-----------|----------------------------------|
| G1 | `agents_router`: `draft_teleology`, `bridge_gaps`, `draft_initiatives`, `_run_draft_process_tags`, `_run_draft_ontology_links`, `draft_bpmn_edits`; `alignment_router`: `build_alignment_stream_slice`, `build_alignment_report`; `connectors_router`: `connect`, `preview`; `engagements_router.delete_engagement`; `gaps_router.analyze`; `ontology_router`: `initialize_graph`, `_load_ontology_payload`, `create_link`, `unlink`; `reality_router.get_reality_report` | no: each DB block is self-contained |
| G2 | `process_model_router`: `get_process_model`, `validate`, `add_step`, `update_step`, `delete_step`, `add_global`, `delete_global`, `seed_from_baseline`, `seed_from_process` | **yes**: each ends `return await _build_response(session, …)`, which awaits `fuseki.ancestor_map` with the session open |
| G3 | `agents_router.run_due` | **yes**: one session held across every scheduled model job it awaits |
| exempt | `main.lifespan` (`init_db()`) | runs before the server accepts a request, so it can hold nothing up |

`_load_ontology_payload` serves the ontology page's reads, the ones PB-130 saw
queue behind a model call.

**Measured, live, HEAD `385856c`.** One worker. A `psql` session held
`LOCK TABLE … IN ACCESS EXCLUSIVE MODE` for 5s. A route that reads that table
was called during the lock, and `GET /openapi.json` probed the event loop every
100 ms:

| route, waiting ~4.5s on the lock | DB read runs | loop probe max | probes answered |
|---|---|---|---|
| `GET …/progress` (locks `process_states`) | in `to_thread` | **0.04s** | 41 |
| `GET /process-model/{eng}/{stream}` (locks `process_steps`) | inline | **4.13s** | 2 |

So one slow read froze the whole API for the length of the read. PB-130
measured direct Postgres reads of up to 7.1s under memory pressure, and at that
length, any of these 28 would freeze the API for the full 7.1s.

## Approach

**One rule:** no `async def` in `services/api` makes a DB call except inside a
function it hands to `asyncio.to_thread`. That is the pattern this codebase
already uses. Not `def` handlers: FastAPI's threadpool would work, but it
would be a second pattern for the same thing, and most of these functions
await something else as well.

- **G1: wrap each DB block.** Each `with get_session()` block, or sync helper
  call, becomes a nested sync function run with `await asyncio.to_thread(...)`.
  What it computes and how it handles errors do not change. An
  `HTTPException` raised in the thread propagates through `to_thread`
  unchanged.
- **G2: split `_build_response`.**
  - A sync `_load_model(session, engagement_id, stream_type)` does every DB
    read, including the `ProcessStateRow` read that today happens after the
    `await`.
  - `async def _build_response(engagement_id, stream_type, write=None)` runs
    `write(session)` (the route's own mutation and commit) and then the load in
    **one** thread call: one session and the same write-then-read order as
    today. It then awaits `fuseki.ancestor_map` with the session **closed**
    and finishes in memory.
  - Each of the nine routes passes its mutation as `write`.
- **G3: split `run_due` into a load, the jobs, and a persist.**
  - A thread call selects the due rows and expunges them.
  - The loop awaits each job and marks each detached row in memory.
  - One thread call merges the rows, writes the audit records and commits
    once.
  - It is still **one commit at the end**, as today, and a model job no
    longer holds a DB connection open for its whole duration.
- **The guard: `services/api/tests/test_event_loop_db.py`.**
  - **Static.** The same AST scan as a test. It asserts the set of offending
    async functions is exactly `{main.lifespan}`. The exemption is asserted
    *present*, so a stale one fails, and it carries its reason. A floor on the
    number of DB-reaching sync functions found makes a broken scan read as
    broken rather than clean.
  - **A second static rule, added in review.** No `async def` may take a
    `session` parameter. The scan keys on how a session is *opened*; a function
    handed an open session would query on the loop unseen, which is exactly
    the old `_build_response(session, …)`.
  - **Behavioural.** The same ticker method as `test_llm_event_loop.py`, with
    `get_session` slowed by 0.5s in a thread-safe way. It asserts the loop
    stall stays under half of that while `get_process_model` (G2) and
    `gaps_router.analyze` (G1, model stubbed) run. Both are red on HEAD.
  - **Live.** The lock measurement above is re-run after the change and
    recorded in the review.

### Not done

- `main.lifespan`: exempt, as above.
- Sync `def` routes are already run in FastAPI's threadpool and are untouched.
- No change to what any route returns, raises or writes. Existing route tests
  are the check on that.
- The threadpool size and connection-pool size are untouched. If the sweep
  ever made either the bottleneck, the probe would show it.

## Pillars

- P1 applies — this record, after the AST inventory and the live lock measurement; every path checked with `pg._any(path, pg.design_scope(text))`.
- P2 applies — no new dependency; `asyncio.to_thread` as already used in five places in this API.
- P3 gap — PB-103: no span shows time spent blocked on the loop; the probe harness stands in.
- P4 applies — guard tests red on HEAD first (static set non-empty; ticker stalls), every assertion mutated, source mutations re-inlining a DB block in each group, all confirmed by hash; full suite before and after.
- P7 applies — Python 3.12 async rules: no blocking I/O on the loop; ruff at the CI pin.
- P8 gap — PB-103.
- P9 n/a — no orchestration change.
- P10 n/a — model routing untouched; the model calls in G1/G3 are already async (PB-130).
- P11 n/a — no new input is read.
- P12 n/a — no credential touched.
- P13 applies — the static guard is the enforcement for every future route: a new inline `get_session()` in an `async def` fails it. Its exemption is asserted present and its scan has a floor, so it cannot pass by matching nothing.
- P14 n/a — no fixture or golden stale.
- P15 applies — "the API is slow" no longer has a cause hidden inside it: the only loop-blocking DB call left is lifespan's, named.
- P16 applies — exceptions raised inside the thread reach the handler unchanged, so 404/400/409 paths stay as they are; G3's persist still commits once, so a failure mid-batch keeps today's all-or-nothing behaviour.

## Deviations

none

## Dependencies

none

## Levers

- `grep-for-siblings` — found by AST and transitively, not by grepping one route.
- `declared-vs-enforced` — the `to_thread` convention existed in five places and nothing enforced it; now a test does.
- `use-existing-apis` — the pattern already in `get_progress`.
- `guards-must-be-able-to-fail` / `test-that-cannot-fail` — exemption asserted present, floor on the scan, red on HEAD.
- `small-verified-slices` — one rule, three mechanical shapes, a live before/after.
