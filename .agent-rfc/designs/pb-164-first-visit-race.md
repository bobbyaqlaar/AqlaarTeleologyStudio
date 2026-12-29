---
status: active
scope:
  - services/api/teleology_router.py
  - services/api/process_router.py
  - services/api/tests/test_first_visit_race.py
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/SPECS.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-164 — two people open a new engagement at once, and both see it

## Problem

Two first visits to a new engagement at the same moment: one shows "Couldn't load this
workspace". Measured with PB-156: three new engagements, each opened in two browser windows
at once, and 3 of 6 windows failed. "Try again" works.

Read in the code on `9a986b8`:

- **a.** `GET /teleology/{id}` reads the rows, adds a stream-level row for each loaded process
  that has none, and commits. The row id is made from the process and the engagement, so two
  first reads insert the same id and the second commit breaks `teleology_rows_pkey`.
- **b.** `GET /process/{id}/{stream}` does the same through `_ensure_state`, on
  `process_states_pkey`. Saving the diagram and tagging a step call the same helper, so a
  first save can fail the same way.
- **c.** Nothing catches it, so the answer is a 500.

**Every GET that writes was listed** by walking each handler's calls. Besides (a) and (b):
connectors (`_ensure_state` there already recovers, PB-076), two sign-in upserts
(`on_conflict_do_update`), and the PDF export's audit row (random id). The ontology GET fills
an empty Fuseki graph with a PUT of the same file: two at once do not fail.

## Approach

1. **Insert what is missing with `ON CONFLICT DO NOTHING`, commit, then read.** Postgres makes
   the second insert wait for the first to commit and then skip the row, and the read that
   follows sees it. Both callers get the row that is stored. `membership.py` already uses the
   Postgres `insert` this way.
2. **The conflict is named**: `id` for a teleology row, `(engagement_id, stream_type)` for a
   process. Any other constraint still raises.
3. **The answer is what was stored, never what this request tried to insert.** For a process
   that matters: `updatedAt` is quoted back on the next save, and the loser's own stamp would
   be answered with 409.
4. **Teleology rows are inserted in one statement, in a fixed order.** Two requests inserting
   the same rows in opposite orders could each wait for the other.
5. **A read with nothing missing writes nothing.** The teleology GET committed every time; it
   now commits only when it inserted.

`IntegrityError` and retry, as in PB-076, was the other way. There a whole seed with random
mapping ids has to be undone. Here each row has a fixed key, so the database can skip it.

A row id cannot belong to another engagement: it ends in the last 8 characters of the
engagement id, which are its whole random part, and the two seeded engagements differ there.

**Not here.** Three *writes* read, see nothing and insert a fixed key: `POST /teleology/{id}/rows`,
the goals draft (`agents_router`) and storing the diagram made from the steps (`process_model_router`).
They are not reads, and each must decide what happens to the text the loser brought. Filed as
PB-165.

## Pillars

- P1 applies — scope above; design before code.
- P2 applies — two edits in place, no shared helper: two calls of one SQLAlchemy function are shorter than a wrapper. No package, table or migration.
- P3 gap — PB-103. No new route and no new span.
- P4 applies — `test_first_visit_race.py` on real Postgres. The race is held open with a real uncommitted insert, so the order is fixed and no code is patched. Red first; every assertion mutated.
- P7 applies — the process handler keeps its database work in `asyncio.to_thread`; the teleology handler is a plain `def`, which FastAPI runs in a thread. Type hints kept.
- P8 n/a — no telemetry contract change.
- P9 n/a — no worker.
- P10 n/a — no model call.
- P11 applies — values are bound parameters; nothing new comes from the caller.
- P12 n/a — no credential touched.
- P13 applies — nothing is weakened: no baseline, budget or existing assertion changes.
- P14 applies — knowledge graph rebuilt. No other baseline holds these.
- P15 applies — losing the race is not a failure and is no longer reported as one; an unknown engagement is still 404.
- P16 applies — if the first insert is rolled back, the waiting one inserts the row itself.

## Deviations

none

## Dependencies

none

## Levers

- `out-of-order-and-repeated` — both orders end with one row and two good answers.
- `grep-for-siblings` — every GET that writes was listed, and the writes with the same shape are filed.
- `ambiguous-signals` — "somebody was first" and "cannot load" are no longer one answer.
- `test-that-cannot-fail` — the test checks that the request is really waiting before it lets the first insert commit.
- `reuse-before-write` — the same Postgres `insert` as `membership.py`.
- Build loop: `split-by-measured-cost` (API shards), `rebuild-dont-add` (knowledge graph).
