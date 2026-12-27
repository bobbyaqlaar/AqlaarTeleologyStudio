---
status: active
scope:
  - apps/web/components/teleology/teleology-workspace.tsx
  - apps/web/lib/navigation/use-save-on-leave.ts
  - apps/web/e2e/target-state-draft.spec.ts
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/review-levers.md
  - docs/UserManual.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-149 — leaving Target State saves unsaved edits

## Problem

Every action on Target State saves the editor's unsaved edits first (PB-147,
PB-148). Leaving the page drops them without a word: the wizard's footer, the
stepper, the breadcrumb, the header's links, the browser's Back, a reload,
closing the tab. The page keeps edits in memory and nothing runs when it goes.

**The owner's decision (2026-12-27)** on "Should leaving Target State also save
unsaved edits (PB-149)?": **"Save on leaving"**, as recommended: the app's own
links save first; the browser warns on reload or close.

## Approach

One hook, `useSaveOnLeave`, used by the Target State page.

1. **The app's links.** While there are unsaved edits, a click on a link to
   another page of the app is held, the edits are saved (`saveThen`, as for every
   other action), then the page opens. If the save fails the page stays, with
   the text and the reason. One listener on the document, not a handler on each
   link: eight components render links around this page, and a new one is covered
   without knowing about it. `next/link` does nothing when the click is already
   prevented. Next's own `onNavigate` was considered: it needs a context and a
   change in each of those components.
2. **Not held:** a click that opens a new tab or downloads, and a link to the page
   that is already open. None of them leaves the page.
3. **Back and forward** cannot be held in the App Router. The page saves as it
   goes away instead.
4. **Reload, close, another site:** the browser asks (`beforeunload`), only while
   there are unsaved edits.
5. **An error is scrolled into view.** The banner is at the top of the page and the
   footer is always on screen, so a refused "Continue" would look like a dead
   button. This is the error half of PB-150; its success half stays open.

**What this accepts.**
- A save on Back that fails has no page left to say so, and the edits are lost.
- A half-typed item, not yet added, is still not saved, and leaving drops it.
- If saving keeps failing, the links keep refusing. Reload, and confirming the
  browser's question, gives the edits up.

## Pillars

- P1 applies — owner-decided; this record precedes the code.
- P2 applies — one hook, no package, no shell component changed.
- P3 n/a — no model call is touched.
- P4 applies — e2e tests red first; every new assertion mutated in a private copy.
- P7 applies — Next 16's own `link.md` read first; listeners removed on unmount; no ref is written during render.
- P8 n/a — emits no telemetry.
- P9 n/a — no orchestration.
- P10 n/a — no model call is touched.
- P11 applies — only links of the same origin are followed by the page; others are left to the browser.
- P12 n/a — no credential.
- P13 applies — no check weakened; the API's own scope check is unchanged.
- P14 applies — the knowledge graph is rebuilt; no other fixture changes.
- P15 applies — a refused link says why, where it can be seen.
- P16 applies — save fails: the page stays with the text; reload is the way out.

## Deviations

none

## Dependencies

none

## Levers

- `irreversible-needs-confirmation` — leaving saves, or the browser asks.
- `single-source-of-truth` — one value says whether there are unsaved edits, for every action and for leaving.
- `out-of-order-and-repeated` — a second click while the save runs does nothing; a save already running is not sent twice.
- `screens-tell-the-truth` — a refused link is explained in view.
- `test-the-contract` — asserted in a browser, and read back through `GET`.
