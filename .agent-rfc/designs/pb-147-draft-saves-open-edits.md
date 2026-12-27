---
status: active
scope:
  - apps/web/components/teleology/teleology-workspace.tsx
  - apps/web/components/teleology/teleology-row-editor.tsx
  - apps/web/lib/teleology/open-row.ts
  - apps/web/lib/teleology/open-row.test.ts
  - apps/web/e2e/target-state-draft.spec.ts
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/review-levers.md
  - docs/UserManual.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-147 and PB-144 — a draft saves the open editor first, and the editor is on the right row

## Problem

**PB-147.** "Draft with AI" reloads the matrix, and the editor resets from the
reloaded row. **Seen in the browser on 2026-12-27:** a gap added in the editor
and not saved was gone after a draft, under a green banner. `loadMatrix` also
swaps the whole page for a loading message, which unmounts the editor, so text
half-typed in an "Add gap…" box goes too.

**PB-144.** `loadMatrix` selects `data.rows[0]` whatever the active stream is.
**Seen:** O2C active, the table shows O2C, the editor under it Concept to Market.

**The owner's decision (2026-12-27)** on "Should I make a draft save the open
editor's unsaved changes first (PB-147)?": **"Save them first"**. PB-144 was
recommended to go first in the same message, because an automatic save writes to
whatever row the editor is on.

## Approach

1. **The open row is computed, not stored.** The page keeps the selected row's
   id. `openRow(streamRows, id)` gives that row if it is in the active stream,
   else the stream's process-wide row, else its first. No path can leave the
   editor on another stream.
2. **The page holds the edits, tied to the row object they were made on.** The
   editor becomes controlled. Edits made on one row are never read against
   another, and the timer that copied a row into editor state is gone: with it,
   an automatic save in that gap could write one row's text onto another.
3. **Draft:** if `unsavedFields(row, fields)` finds a change, `PATCH` it, then
   draft. The banner says the changes were saved. If the save fails, nothing is
   drafted, the banner says so, and the text stays in the editor.
4. **While a draft runs the editor is read-only**, or text typed during the call
   would be lost the same way.
5. **The reload after a draft keeps the page mounted**, so a half-typed item
   stays in its box.
6. "Save outcomes" and the automatic save send the same thing: `fieldsToSave`,
   which drops an objective with no statement, as the button always has.

**What this accepts.** An objective with a KPI and no statement is not saved, by
the button or by a draft. A half-typed item is kept, not saved: nobody added it.

**Not here.** Submit for review, Add row and picking another row or stream also
drop unsaved edits. The owner was asked about drafts. Filed as PB-148.

## Pillars

- P1 applies — owner-decided; this record precedes the code; paths checked with `pg._any(path, pg.design_scope(text))`.
- P2 applies — two pure functions and a type in `lib/`, one state moved up, one effect removed; no package.
- P3 gap — PB-103. No LLM call emits a span; none added.
- P4 applies — an e2e spec, red first, for what the screen does; unit tests for the pure functions; every new assertion mutated.
- P7 applies — a client component; no state is set in an effect to copy a prop.
- P8 n/a — emits no telemetry.
- P9 n/a — no orchestration.
- P10 n/a — the model call is unchanged.
- P11 n/a — no new untrusted content reaches a prompt or the page.
- P12 n/a — no credential.
- P13 applies — no check weakened; a row the user may not edit is never saved.
- P14 applies — the knowledge graph is rebuilt; no other fixture changes.
- P15 applies — a green banner no longer hides a loss; a failed save is not reported as a failed draft.
- P16 applies — save fails: no draft, text kept. Draft fails after a save: the banner says the changes were saved.

## Deviations

none

## Dependencies

none

## Levers

- `irreversible-needs-confirmation` — nothing typed is discarded by a draft.
- `screens-tell-the-truth` — the editor shows the active stream.
- `single-source-of-truth` — the open row is derived from the matrix; there is no second copy.
- `test-the-contract` — asserted in a browser against the real API, and read back through `GET`.
- `grep-for-siblings` — every caller that replaces the open row listed; the rest is PB-148.
