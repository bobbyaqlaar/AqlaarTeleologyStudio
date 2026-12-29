---
status: active
scope:
  - services/api/process_model_router.py
  - services/api/tests/test_process_model_ownership.py
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/SPECS.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-166 — a process-model row is reached only through its own engagement

## Problem

The membership gate checks the engagement in the address. Five process-model writes then take a
second id and never check that it belongs to that engagement, so a consultant on A reaches into B:

- **a.** `PATCH …/steps/{step_id}` and **b.** `DELETE …/steps/{step_id}` change B's step, and draw
  A's diagram again, so B keeps one that no longer matches. Reproduced with PB-165.
- **c.** `DELETE …/globals/{global_id}` reads the same way.
- **d.** `POST …/steps` takes any `methodId`: the answer then carries the name and the typed
  parameters of B's method.
- **e.** `POST /methods` takes any `actorId`: A's diagram then names B's actor.

The caller needs the id, 8 random hex digits. Every other router that takes a child id was read
(comments, connectors, evidence, solutions, goals): each one that reads or changes a row by its id
checks the engagement. A goal link and a comment's target keep the id they are given, but only in the
caller's own engagement, and touch no other row.

## Approach

1. **One lookup for a step or a variable**, `_in_process`: the row, or nothing when the engagement
   or the process differs from the address. Used by a, b and c.
2. **Another engagement's row looks exactly like one that does not exist.** `PATCH` answers 404.
   `DELETE` keeps its answer for an id that is gone (200 and the current steps) and changes
   nothing: a 404 only for rows that exist elsewhere would tell the caller that they do. This
   differs from the backlog row, which asked for 404 on both.
3. **One rule for methods and actors**, `_usable_in`: a shared one (no engagement) or the
   engagement's own. d answers the 404 it has for an unknown method, e the one for an unknown
   actor. A shared method needs a shared actor, because every engagement can see it.

**Not here.** Who may create or delete a *shared* actor or method is unchanged.

## Pillars

- P1 applies — scope above; design before code.
- P2 applies — two small helpers for five routes. No package, table, migration or route.
- P3 gap — PB-103. No new route and no new span.
- P4 applies — one test per route on real Postgres, with two people on two engagements; red first, then mutated.
- P7 applies — the lookups stay inside the threads that already hold the session. Type hints kept.
- P8 n/a — no telemetry contract change.
- P9 n/a — no worker.
- P10 n/a — no model call.
- P11 applies — an id from the caller is not trusted to match the address.
- P12 n/a — no credential touched.
- P13 applies — nothing is weakened: no baseline, budget or existing assertion changes.
- P14 applies — knowledge graph rebuilt. No other baseline holds these.
- P15 applies — a foreign id and an unknown id give the same answer.
- P16 n/a — a refused write changes nothing, so there is nothing to recover.

## Deviations

none

## Dependencies

none

## Levers

- `grep-for-siblings` — every `session.get` in every router, and every id in a payload, was read. Two are stored as given; see Problem.
- `reuse-before-write` — the check the other routers make, once per kind of row.
- `ambiguous-signals` — see P15.
- `test-that-cannot-fail` — each test also makes the same call on the caller's own row, which must work.
- Build loop: `split-by-measured-cost` (API shards), `rebuild-dont-add` (knowledge graph).
