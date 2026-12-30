---
status: active
scope:
  - services/api/handoff_router.py
  - services/api/export_router.py
  - services/api/main.py
  - services/api/stream_scope.py
  - services/api/engagements_router.py
  - services/api/tests/test_handoff.py
  - apps/web/app/engagements/[id]/handoff/page.tsx
  - apps/web/app/engagements/[id]/review/page.tsx
  - apps/web/components/review/handoff-card.tsx
  - apps/web/components/review/review-workspace.tsx
  - apps/web/lib/api/engagement-export-service.ts
  - apps/web/lib/constants/navigation.ts
  - apps/web/lib/review/sign-off.ts
  - apps/web/lib/review/sign-off.test.ts
  - apps/web/lib/nav-truth.test.ts
  - apps/web/lib/nested-honesty.test.ts
  - apps/web/e2e/handoff.spec.ts
  - apps/web/e2e/lib/demo-recording-flow.ts
  - docs/**
  - README.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-105 — step 7 signs off the work and hands it off

## Problem

Step 7 is a review queue at `/review`. Nothing says whether the engagement is signed off, and nothing can
be handed over: the only export is a summary PDF under Settings, which has no initiatives, no names of who
approved, and rows nobody approved. Owner, 2026-12-20: step 7 hands off **both** a sign-off document pack
(approved teleology, gaps, initiative portfolio) and a spreadsheet of initiatives.

## Approach

1. **`GET /engagements/{id}/handoff.pdf`**, the document pack: who approved each process and when, the
   approved target-state rows (objectives with their measures, gaps, ambitions, themes), and the accepted
   initiatives. Built with reportlab and the helpers of `export_router`.
2. **`GET /engagements/{id}/initiatives.csv`**, the spreadsheet: one line for each accepted initiative.
   UTF-8 with a byte-order mark, so Excel opens it with the right letters.
3. **One definition of signed off:** every process that is switched on and loaded is approved. It is what
   ticks step 7 today; `loaded_in_scope` in `stream_scope.py` now holds it for both.
4. **The pack never looks more final than it is.** Not signed off: the first page says which processes are
   not approved and every page is marked DRAFT. A row edited after its approval says so. Rows and
   initiatives left out are counted.
5. **Step 7's page is `/engagements/[id]/handoff`**, named *Sign-Off & Handoff*: the review queue, then a
   card with the sign-off state and the two downloads. `/review` redirects there. The three strings that
   the backlog row names go back to the sign-off wording.
6. An approval refreshes that card and the stepper's tick; both were stale until a reload.

**CSV, not .xlsx.** Excel, Numbers and Sheets open it. `.xlsx` needs a new package, which is the owner's call.

**Not here:** freezing a signed-off version (PB-056), a required second reviewer (PB-054), solution options
in the pack (the owner named three contents), a letterhead. Helvetica has no Arabic or Chinese letters, in
this pack as in the summary PDF.

## Pillars

- P1 applies — scope above; design before code.
- P2 applies — one router, one card, one pure function. No package, table or migration.
- P3 gap — PB-103. Two routes with no span, as every router.
- P4 applies — API tests on real Postgres, unit tests for the card's state, one browser journey; red first, then mutated.
- P7 applies — plain `def` handlers, so FastAPI runs them in a thread; Pydantic is not needed for a file. `use client` on the card.
- P8 n/a — no telemetry contract change.
- P9 n/a — no worker.
- P10 n/a — no model call.
- P11 applies — typed text is escaped before reportlab reads it as markup, and a CSV cell that would start a formula is made text.
- P12 n/a — no credential touched.
- P13 applies — `nav-truth.test.ts` changes with the route it pins; it still pins label to title.
- P14 applies — knowledge graph rebuilt.
- P15 applies — "nothing accepted" and "not signed off" are written out, never an empty table.
- P16 applies — a failed download says why beside its button and can be pressed again; nothing is stored but the audit event.

## Deviations

none

## Dependencies

none

## Levers

- `search-before-writing` — the PDF helpers, stream labels, download helper and review page are reused.
- `ambiguous-signals` — see points 4 and P15.
- `validate-on-the-receiving-side` — see P11. PB-158 is the same fault in the older export and stays open.
- `docs-match-behaviour` — README, SPECS, UserManual and the manual script name step 7.
- Build loop: `split-by-measured-cost` (API shards), `rebuild-dont-add` (knowledge graph).
