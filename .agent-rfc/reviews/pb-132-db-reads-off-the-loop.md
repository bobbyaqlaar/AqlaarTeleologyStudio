# Review — pb-132-db-reads-off-the-loop

Design: `.agent-rfc/designs/pb-132-db-reads-off-the-loop.md`

**Files:** `services/api/agents_router.py`, `services/api/alignment_router.py`,
`services/api/connectors_router.py`, `services/api/engagements_router.py`,
`services/api/gaps_router.py`, `services/api/ontology_router.py`,
`services/api/process_model_router.py`, `services/api/reality_router.py`,
`services/api/tests/test_event_loop_db.py` (new),
`services/api/tests/test_agent_schedules.py`, `docs/PRODUCT_BACKLOG.md`,
`docs/PRODUCT_ARCHIVE.md`, `docs/review-levers.md`, `handoff.md`,
`.agent-rfc/fixtures/knowledge_graph.json`.

`apps/web/AGENTS.md` sends a code change under `apps/web` to a guide in
`node_modules/next/dist/docs/` first. **No file under `apps/web` changes**, so
no guide applies and none is claimed.

**The session was interrupted by a usage limit mid-inventory.** On resuming,
the design record, holding the inventory and the before-measurement, was
written to the repo first, with an in-flight note in `handoff.md`, before any
code. That note is removed in this commit.

## Measurements

Live, one uvicorn worker, Playwright's command. A `psql` session held
`LOCK TABLE … IN ACCESS EXCLUSIVE MODE` for 5s. During the lock, a route that
reads that table was called, and `GET /openapi.json` probed the loop every
100 ms:

| | route wait | loop probe max | probes answered |
|---|---|---|---|
| before, `progress` (already `to_thread`) | 4.51s | 0.04s | 41 |
| **before, `process-model` (inline)** | 4.34s | **4.13s** | **2** |
| after, `progress` | 5.21s | 0.03s | 48 |
| **after, `process-model`** | 4.55s | **0.03s** | **42** |

After the change, six converted read routes were called live (process-model,
validate, ontology, reality, alignment, progress): all returned 200, and the
log has no traceback.

## How the sweep was done

The 28 functions came from an AST scan, not grep. It is transitive and
cross-module, over 54 DB-reaching sync functions. The scan itself became the
test. Most G1 blocks were moved by a small transformer that refused any
ambiguous match: it asserted its start marker was unique, or anchored to one
function. It stopped once on a marker that occurred twice, and that one was
re-anchored, not forced. Two blocks were hand-written because they `return`
early from inside the `with` (`connectors_router.preview`'s connection check)
or rebind an outer name (`draft_initiatives`' `replaced`, now local to its
thread function).

## Pass 1 — findings: 3

**Finding 1 — the transformer once pulled a line too far.** In
`build_alignment_report`, my end marker included the next statement, and
`stream_models: list[…] = []` was nested into the thread function and split.
It was caught by reading the result before formatting, and fixed by hand. The
alignment tests pass.

**Finding 2 — the guard had a blind spot.** The scan keys on how a session is
*opened*. An `async def` handed an open session, which is the shape the old
`_build_response(session, …)` had, would query on the loop without the scan
seeing it. Added `test_no_async_function_is_handed_a_session`. Mutation S8
adds an `async def _probe(session)` and fires.

**Finding 3 — loose types in `run_due`.** `_load_due() -> list` and
`outcomes: list[tuple[object, …]]` are now `list[AgentScheduleRow]` and
`tuple[AgentScheduleRow, …]` (P7).

Also verified in this pass, no finding:

- **Exceptions.** An `HTTPException` raised inside a thread function reaches
  the handler unchanged through `asyncio.to_thread`, and `with get_session()`
  still closes the session on that path. The route suites (488, then 489)
  cover the 404/400/409 paths.
- **Detached objects.** Objects returned from a thread are used after their
  session closes, exactly as they were used after the `with` before
  (`draft_bpmn_edits`' engagement, state, comments, teleology rows; the
  expunged rows in reality and alignment). Only the thread changed, and a
  detached object carries no session to be thread-unsafe with.
- **Transactions.** Every G1 persist block is moved whole, so each one is still
  one session and one commit. G2 keeps write-then-read in one session. G3
  keeps a single commit at the end. **A new `run_due` persistence test passes
  on HEAD's code and on the new code.** It checks that the run was written
  back, `next_due_at` advanced by the interval, and one `succeeded` audit
  record exists, so it pins behaviour rather than the change. Dropping the
  `merge` fires it (S7).
- **Executor size.** The default executor is `min(32, cpu+4)` = 12 threads.
  These reads used to be serialised on the loop, so up to 12 at once is
  strictly more concurrency.

## Pass 2 — findings: 0

I re-read the full diff of all eight modules, both records, the archive row and
the handoff changes:

- the `run_due` audit `detail` keys are unchanged;
- `_load_stream_labels` mutates its outer dict before anything reads it;
- the ontology helper calls keep their argument order;
- `preview`'s "not connected" message is unchanged;
- the `lifespan` exemption carries its reason and is asserted to still be
  needed.

Nothing found.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one pattern (asyncio.to_thread with a nested sync function), the one this API already used in five places; G2's nine routes share one split _build_response instead of nine copies; the scan lives once, in the test.
Group 2 · Quality / safety            [x] checked — exceptions, session closing and transaction boundaries preserved per block; run_due's write-back pinned by a test green on HEAD and on this change; no route's response, status codes or writes change (489 API tests, 6 live routes 200).
Group 3 · Architecture / hygiene      [x] checked — `declared-vs-enforced`: the to_thread convention was a habit in five places and is now a test over every module. PB-132 archived with the before/after measurement; PB-130 stays open (host memory) and PB-133 (web) is unaffected.
Group 4 · Process                     [x] checked — inventory and live measurement before the design; design written before code and, after the usage-limit interruption, before anything else; every path checked with pg._any(path, pg.design_scope(text)); staged by explicit path; one commit.
Group 5 · Intuitive UI                [x] n/a — no screen changes.
Group 6 · Signal integrity            [x] checked — 24 mutations, all fired: 16 test-side, each demanding something false (the empty set, the exemption, the floor, each ticker's answer/duration/stall, the run_due counts/detail/write-back/next-due/audit, the session rule), and 8 source-side (a DB block re-inlined in each of G1 gaps/reality/ontology/initiatives, G2's load, G3's load; G3's merge dropped; an async def given a session). Each confirmed by sha256 to have changed the file and restored after. Red on HEAD: the static set listed the offenders; the two ticker tests read 0.52s/0.52s and 0.59s/0.69s held.
Group 7 · Auth & session integrity    [x] n/a — no cookie, header, token or scope changes; the membership gate was already on to_thread and is untouched.

Tests added:           services/api/tests/test_event_loop_db.py — five: no async function reaches the DB on the loop (static, transitive, cross-module); none is handed a session; the exemption is still needed and the scan resolves ≥40 DB-reaching functions; get_process_model and gaps analyze each keep the loop stall under half of a 0.5s slowed session.
                       services/api/tests/test_agent_schedules.py — one: run_due writes back the run, advances next_due_at by the interval, and records one succeeded audit event (green on HEAD and after).
Mutation-checked:      yes — 24, all fired. See Group 6.
Gates run:             2026-12-12 on 385856c + this change.
                         API  489 passed (483 before; +6)
                         Unit cd apps/web && npm test, .next/dev/types and .next-sso-required cleared first: 254 pass, 0 fail
                         tsc / lint: not re-run — no file under apps/web changes
                         ruff 0.15.20  check: All checks passed!   format --check: clean
                         bash .githooks/process-gate kg check: ✅ 447 files, 192 guardrails, 128 edges
                         live lock probe: process-model loop stall 4.13s → 0.03s; 6 converted routes 200, no traceback
```

## Pass 3 — findings: 0

Scope: PB-105 against this design, by reading the change in `engagements_router.py`, and the new `handoff_router.py`. The sign-off above is for this design's own work and is not repeated.

`get_progress` still reads inside `_load_db_state`, on a thread. The two new routes are plain `def`, as `export_pdf` already is, so FastAPI runs them off the loop; neither file has an `async def`.

Run for this pass on 2026-12-30: 16 API test files that guard these designs, 185 passed; ruff 0.15.20 check and format clean. Not checked by CI.
