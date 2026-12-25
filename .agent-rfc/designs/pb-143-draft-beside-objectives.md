---
status: active
scope:
  - services/api/agents_router.py
  - services/api/teleology_router.py
  - services/api/tests/test_step4_target_state.py
  - services/api/tests/test_llm_stub.py
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/review-levers.md
  - docs/UserManual.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-143 — a draft goes beside the objectives a consultant measured

## Problem

Since `029ec30`, `objectives` is the source of truth on a Target State row and
`goals` its projection. `update_row` keeps the two together;
`agents_router.py::draft_teleology` writes `goals` only.

**Measured on `36dc57e`:** a P2P row with one objective ("Cut invoice cycle
time", KPI days, 12 → 5), then "Draft with AI" → `goals` holds the two drafted
sentences, `objectives` still the old one. The screen shows objectives, so the
consultant is told "AI drafted 1 row(s)" and sees none of them. The alignment
score, the PDF and the next agent's prompt read `goals`, so they use text nobody
can see, and the measured objective is missing from it.

**The owner's decision (2026-12-25):** add the drafted objectives **beside** the
measured ones.

## Approach

1. **`teleology_router.add_drafted_goals(row, drafted)`**, beside the helpers
   that already own the shape of an objective, called by `draft_teleology` for
   an existing row and for a new one.
   - Every objective on the row stays, unchanged and first: id, statement, KPI,
     current, target, horizon, owner.
   - Each drafted goal is added after them as an objective with a statement and
     nothing else. The agent does not invent a KPI or a target.
   - A drafted sentence already on the row (case and outer spaces ignored) is not
     added again, so a second click with the same answer changes nothing.
   - `goals` is then set from the result, as `update_row` does, so the two cannot
     disagree after a draft.
2. **A row with `goals` and no `objectives`** (written before `029ec30`, or by an
   API client) keeps those goals: they become its first objectives, through
   `_objectives_from_goals`, which is how the screen already shows them.
3. If the two already disagree, `objectives` wins, as it does on every read and
   on the next save.

**What this accepts.** Nothing is removed, so repeated drafts from a real model,
which words things differently each time, make the list longer. Each has a
Remove button. Replacing earlier drafts would need a mark for "drafted and never
touched", and a wrong guess would delete a consultant's text.

**Not here.** `gaps`, `ambitions` and org themes are still replaced by a draft,
as they were. The owner was asked about objectives and answered about objectives;
the rest is filed as its own row. `PATCH` with `goals` alone also leaves
`objectives` as they are; no screen sends it (only tests do).

## Pillars

- P1 applies — owner-decided; this record precedes the code; paths checked with `pg._any(path, pg.design_scope(text))`.
- P2 applies — reuses `_normalize_objectives` and `_objectives_from_goals`; one function; no package. `agents_router` gains one import from `teleology_router`, which imports nothing from it.
- P3 gap — PB-103. No LLM call emits a span; none added.
- P4 applies — red through the route first; every new assertion mutated, sha256 before and after.
- P7 applies — the write stays inside the existing `asyncio.to_thread` block; no model changes.
- P8 n/a — emits no telemetry.
- P9 n/a — no orchestration.
- P10 gap — PB-103. The model call is unchanged and still bypasses the gateway.
- P11 applies — drafted text is data: stored as a statement, held to `DRAFT_SCHEMA`, blank or non-text entries dropped by the helper.
- P12 n/a — no credential.
- P13 applies — no check weakened; the row's approval guard (`skipped_not_draft`) is unchanged.
- P14 applies — the knowledge graph is rebuilt; no other fixture holds a drafted row.
- P15 applies — "AI drafted N row(s)" was true of a field nobody saw; the drafted text is now on the screen that says so.
- P16 n/a — no fallback added.

## Deviations

none

## Dependencies

none

## Levers

- `single-source-of-truth` — `goals` is derived from `objectives` on this write too.
- `out-of-order-and-repeated` — the same draft twice leaves one copy.
- `irreversible-needs-confirmation` — nothing a consultant measured is removed, so there is nothing to confirm.
- `test-the-contract` — asserted through the draft route and read back through `GET`.
- `search-before-writing` — both existing helpers reused.
- `grep-for-siblings` — every writer of `goals` listed: `update_row`, `draft_teleology`.
