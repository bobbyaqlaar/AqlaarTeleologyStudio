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
# PB-146 — a draft goes beside everything on the row

## Problem

PB-143 made "Draft with AI" add its objectives beside the ones on a Target State
row. The same call still assigns `gaps`, `ambitions` and `org_ambitions`, so what
was there is gone. **Seen in the browser on 2026-12-25:** a gap a consultant
typed disappeared, and the banner said only "AI drafted 1 row(s)".

`ambitions` also holds text nobody typed on this screen: accepting a solution
option adds its title there (`solutions_router.py`). A draft removed that too.

**The owner's decision (2026-12-27), asked whether gaps, ambitions and org themes
should also be added beside typed ones: "Add those beside too".**

## Approach

1. `teleology_router.add_drafted_goals(row, drafted)` becomes
   **`add_draft(row, drafted)`** and takes the agent's whole row, so one function
   owns what a draft may do to a row. `draft_teleology` calls it for an existing
   row and for a new one, and assigns none of the four fields itself.
2. **One rule for every list, `_beside(stated, drafted)`:** what is stated stays,
   unchanged and first; each drafted text follows, trimmed; blank, non-text and
   already-stated text (case and outer spaces ignored) is skipped. It is the rule
   PB-143 wrote for objectives, moved out of that function.
3. **Org themes merge per theme.** A theme the draft says nothing about keeps its
   list. The four known themes are always present, as every reader expects.
4. Objectives behave exactly as PB-143 left them; its tests stay as they are.

**What this accepts.** As in PB-143: a real model words each draft differently,
so repeated drafts lengthen the lists. Each item has a remove button.

**Not here.** Any change to `apps/web`. Text typed in the open editor and not yet
saved is still lost when a draft returns; the API never sees it. Filed as PB-147.

## Pillars

- P1 applies — owner-decided; this record precedes the code; paths checked with `pg._any(path, pg.design_scope(text))`.
- P2 applies — one helper replaces an inline loop; no second copy of the rule; no package.
- P3 gap — PB-103. No LLM call emits a span; none added.
- P4 applies — red through the route first; every new assertion mutated in a private copy, sha256 before and after.
- P7 applies — the write stays inside the existing `asyncio.to_thread` block; new lists are assigned, so SQLAlchemy sees the JSONB change; no model changes.
- P8 n/a — emits no telemetry.
- P9 n/a — no orchestration.
- P10 gap — PB-103. The model call is unchanged and still bypasses the gateway.
- P11 applies — drafted text is data: held to `DRAFT_SCHEMA`, blank or non-text entries dropped.
- P12 n/a — no credential.
- P13 applies — no check weakened; the row's approval guard (`skipped_not_draft`) is unchanged.
- P14 applies — the knowledge graph is rebuilt; no other fixture holds a drafted row.
- P15 applies — "AI drafted N row(s)" no longer hides a removal.
- P16 n/a — no fallback added.

## Deviations

none

## Dependencies

none

## Levers

- `single-source-of-truth` — one function decides what a draft does to a row.
- `irreversible-needs-confirmation` — nothing on the row is removed, so there is nothing to confirm.
- `out-of-order-and-repeated` — the same draft twice leaves one copy in every list.
- `test-the-contract` — asserted through the draft route and read back through `GET`.
- `grep-for-siblings` — every writer of the three fields listed: `update_row`, `solutions_router`, `draft_teleology`.
