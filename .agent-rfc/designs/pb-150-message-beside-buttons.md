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
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-150 — Target State answers beside the button that was clicked

## Problem

The page's banner is at the top. "Save outcomes", "Submit for review", "Reset to
draft", "Approve" and "Reject" are at the end of a long editor. **Seen in the
browser on 2026-12-27** at 1211 × 908: after "Submit for review" no message is on
the screen. Since PB-149 an error is scrolled to, which takes the reader away
from the buttons; a success is still out of view.

**The owner's decision (2026-12-27)** on "Should Target State's success message
appear beside the buttons (PB-150)?": **"Show it there"**.

## Approach

1. **One message, in one of two places.** The banner state gains a `place`. The five
   buttons at the end of the editor answer directly under themselves, success and
   error alike. Everything else keeps the top of the page: drafting, adding a
   row and picking a row or stream are clicked there, and a refused link is about
   the whole page.
2. **Under the buttons, not above them.** A message that appears above would move the
   buttons from under the pointer.
3. **Brought into view by the smallest scroll** (`block: "nearest"`), which is none
   when it is already visible. That covers buttons at the very bottom of the
   screen. A message at the top is scrolled to only when it is an error, as before.

**What this accepts.** "Your changes were saved." after picking a row from a table
that was scrolled down can still be out of view. The page shows the other row, so
the click visibly did something.

## Pillars

- P1 applies — owner-decided; this record precedes the code.
- P2 applies — the same `StatusBanner`, one new prop on the editor; no package.
- P3 n/a — no model call is touched.
- P4 applies — e2e test red first; every new assertion mutated in a private copy.
- P7 applies — a client component; scrolling stays in an effect, no state is set there.
- P8 n/a — emits no telemetry.
- P9 n/a — no orchestration.
- P10 n/a — no model call is touched.
- P11 n/a — no new untrusted content.
- P12 n/a — no credential.
- P13 applies — no check weakened.
- P14 applies — the knowledge graph is rebuilt; no other fixture changes.
- P15 applies — a save that worked and a save that failed both say so where the reader is.
- P16 n/a — what happens on failure is unchanged; only where it is said.

## Deviations

none

## Dependencies

none

## Levers

- `screens-tell-the-truth` — the answer is on the screen the click was made on.
- `single-source-of-truth` — one banner state, so never two messages.
- `test-the-contract` — asserted in a browser, by what is in the viewport.
