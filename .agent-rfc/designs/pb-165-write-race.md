---
status: active
scope:
  - services/api/teleology_router.py
  - services/api/agents_router.py
  - services/api/process_model_router.py
  - services/api/tests/test_first_visit_race.py
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/SPECS.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-165 — two people write the same new thing at once, and nothing is lost

## Problem

PB-164 fixed two first *reads*. Three writes have the same shape: read, see nothing, insert a
fixed key. Run on `fefda49`:

- **a. Adding a function to the goals** (`POST /teleology/{id}/rows`): 500 for the second.
- **b. The goals draft** (`draft-teleology`): the second insert of a row breaks the key, so the
  whole draft is lost after the wait for the model. Reproduced by the new tests, with a fixed reply.
- **c. Storing the diagram made from the steps** (`_persist_generated_bpmn`): 500 for the second,
  when the process has no stored diagram.
- **d. The error in (c) was hiding something worse.** Once the diagram exists nothing collides,
  and two writes both succeed on what each read before the other. **Measured:** two
  `seed-from-baseline` at once answer 200 twice and leave **190 steps instead of 95**; two added
  steps get the same place, and the diagram lacks one of them. Making (c) an upsert and nothing
  else would turn its 500 into (d).

## Approach

1. **Goal rows: insert what is missing, then read** — PB-164's insert becomes
   `insert_missing(session, rows)`, which returns the ids this call stored. The goals page, adding
   a function and the draft all use it. It sorts by id, so callers cannot deadlock. The id was
   spelled in three places; `blank_row` now makes it.
2. **Adding a function** returns the stored row, as it already does when the row was there first.
   Only the call that stored it writes the audit event.
3. **The draft adds to what is stored.** It inserts the missing rows blank, then reads the
   process's rows with `FOR UPDATE`, in id order, and only then looks at the status and puts the
   drafted text beside what is there. Text somebody typed meanwhile stays (PB-143, PB-146), and
   a row submitted or approved meanwhile is skipped.
4. **Step writes take turns.** Seeding (both kinds), adding, changing and deleting a step first
   lock the engagement row, as the participants screen does (PB-139). The second waits, then
   reads the first one's steps. A second seed replaces the first, which is what "replace" means.
5. **`FOR NO KEY UPDATE`, not `FOR UPDATE`.** A first visit inserts rows that point at the
   engagement, and that needs a share of its key. Under `FOR UPDATE` every first visit would wait
   for the step write, and one caught between storing its row and that check would deadlock with it.
6. **The diagram is one upsert**, because a first visit stores it without that lock. It replaces
   the XML and the stamp and keeps `element_meta`, as the update did.

The lock is held for one short transaction and covers the engagement, not one process: there is
no row per process to lock before the first visit.

**Not here.** Saving a diagram, tagging a step or editing a goal row still overwrites what was
stored between its own read and write; the diagram has the stamp for that (S15). `PATCH` and
`DELETE …/steps/{step_id}` do not check that the step belongs to the engagement: filed as PB-166.

## Pillars

- P1 applies — scope above; design before code.
- P2 applies — one helper for three callers, one lock helper for five routes. No package, table or migration.
- P3 gap — PB-103. No new route and no new span.
- P4 applies — the race tests of PB-164 on real Postgres, held open by a real transaction. Red first; every assertion mutated.
- P7 applies — database work stays in `asyncio.to_thread`; the lock is taken inside the thread and never held across an `await`. Type hints kept.
- P8 n/a — no telemetry contract change.
- P9 n/a — no worker.
- P10 n/a — the model call and its route are unchanged, and no lock is held during it.
- P11 applies — values are bound parameters; drafted text goes through `add_draft` as before.
- P12 n/a — no credential touched.
- P13 applies — nothing is weakened: no baseline, budget or existing assertion changes.
- P14 applies — knowledge graph rebuilt. No other baseline holds these.
- P15 applies — the draft's reply says "created" only for a row it stored, and "updated" for one somebody else did.
- P16 applies — a write that fails releases its lock with its transaction.

## Deviations

none

## Dependencies

none

## Levers

- `out-of-order-and-repeated` — either order ends with one set of steps, one row and both texts.
- `failure-is-not-a-result`, `ambiguous-signals` — two 200s no longer hide doubled steps.
- `reuse-before-write` — one insert for three callers; the engagement lock already used by PB-139.
- `grep-for-siblings` — every caller of `_persist_generated_bpmn` takes the lock.
- `test-that-cannot-fail` — each test checks that the request is waiting before it lets it go on.
- Build loop: `split-by-measured-cost` (API shards), `rebuild-dont-add` (knowledge graph).
