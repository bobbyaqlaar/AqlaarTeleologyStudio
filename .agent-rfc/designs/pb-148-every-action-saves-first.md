---
status: active
scope:
  - apps/web/components/teleology/teleology-workspace.tsx
  - apps/web/components/teleology/teleology-row-editor.tsx
  - apps/web/e2e/target-state-draft.spec.ts
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/review-levers.md
  - docs/UserManual.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-148 — every action on Target State saves unsaved edits first

## Problem

PB-147 made "Draft with AI" save the editor's unsaved edits first. The other
actions still drop them. **Seen in the browser on 2026-12-27:** a gap added and
not saved, then "Submit for review" → the row went to the stakeholder without
it, under a green banner. Read in `teleology-workspace.tsx`: approve, reject and
reset replace the row the same way; "Add row" reloads every row; the page keeps
edits for one row, so editing a second row drops the first one's.

**The owner's decision (2026-12-27)** on "Should submitting and the other actions
also save unsaved edits first (PB-148)?": **"Save there too"**.

## Approach

1. **One `saveEdits(undone)`**, taken out of the draft handler and used by all of
   them. It saves pending edits on the row they were made on and returns the
   sentence for the banner. If the save fails it throws "Your changes could not
   be saved, so <undone>", and the action does not run.
2. **Submit, approve, reject and reset** are four copies of one handler. They
   become one `changeStatus`, which saves first. What is on the screen is what is
   submitted or approved.
3. **Add row** saves first, and reloads without unmounting the page. Its early
   return left every button disabled; that goes too.
4. **Picking another row or stream** saves first, then moves. If the save fails
   the page stays where it is, with the text.
5. **The editor is read-only while anything is being saved**, not only while a
   draft runs: text typed during a save was dropped when the answer replaced the
   row. `locked` and `saving` become one prop.

Because moving saves first, unsaved edits are always on the open row, so an
action changes one row at a time.

**What this accepts.** A half-typed item, not yet added, is not saved, as in
PB-147. It stays in its box, also when another row is opened, as before.

**Not here.** Leaving the page still drops unsaved edits without asking. That is
the wizard's navigation, not an action on this page. Filed as PB-149.

## Pillars

- P1 applies — owner-decided; this record precedes the code; paths checked with `pg._any(path, pg.design_scope(text))`.
- P2 applies — one helper for six callers, four handlers become one; no package.
- P3 n/a — no model call is touched.
- P4 applies — e2e tests red first; every new assertion mutated in a private copy.
- P7 applies — a client component; no state is set in an effect to copy a prop.
- P8 n/a — emits no telemetry.
- P9 n/a — no orchestration.
- P10 n/a — no model call is touched.
- P11 n/a — no new untrusted content.
- P12 n/a — no credential.
- P13 applies — no check weakened; edits exist only where the editor was editable, and the API's own scope check is unchanged.
- P14 applies — the knowledge graph is rebuilt; no other fixture changes.
- P15 applies — "Submitted for stakeholder review." no longer hides a loss.
- P16 applies — save fails: the action does not run and the text stays. Action fails after a save: the banner says the text was saved.

## Deviations

none

## Dependencies

none

## Levers

- `irreversible-needs-confirmation` — nothing typed is discarded by an action on the page.
- `single-source-of-truth` — one function decides when edits are saved.
- `out-of-order-and-repeated` — a click on a row while a save is running does nothing.
- `test-the-contract` — asserted in a browser, and read back through `GET`.
- `grep-for-siblings` — every caller that replaces a row listed above.
