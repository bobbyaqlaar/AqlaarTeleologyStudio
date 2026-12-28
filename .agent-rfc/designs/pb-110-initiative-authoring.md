---
status: active
scope:
  - services/api/solutions_router.py
  - services/api/agents_router.py
  - services/api/initiative_draft.py
  - services/api/teleology_router.py
  - services/api/db_models.py
  - services/api/migrations/versions/t140b4c5d6e7_initiative_person_edited.py
  - services/api/tests/test_initiative_authoring.py
  - apps/web/components/initiatives/**
  - apps/web/lib/initiatives/**
  - apps/web/lib/ai/model-source.ts
  - apps/web/lib/ai/model-source.test.ts
  - apps/web/lib/api/solutions-service.ts
  - apps/web/lib/api/agent-service.ts
  - apps/web/lib/types/index.ts
  - apps/web/lib/shell-type.test.ts
  - apps/web/e2e/initiative-authoring.spec.ts
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/SPECS.md
  - docs/UserManual.md
  - docs/manual-test-script.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-110 — a consultant writes and edits an initiative by hand

## Problem

The initiative portfolio is AI-draft-only (`docs/UI_REVIEW_2026-12-04.md` F6).
Measured on 2026-12-28, on `35a5bb0`, through the API:

- `POST …/initiatives` answers 405 and `PATCH …/initiatives/{id}` answers 404.
- "Draft initiatives with AI" deletes **every** row in `draft`. A row inserted as
  hand-written and a drafted row whose name was changed were both gone after one
  draft. So create and edit alone would build a way to lose work.

**The owner's decisions.** 2026-12-20: build it (plan Q3). 2026-12-28, picked in a
question dialog and relayed by the session that started this one:

1. AI redraft: **"Keep people's drafts"**. Replace only AI drafts nobody has touched;
   keep every draft a person wrote or edited.
2. Editing: **"Back to draft first"**. Only drafts can be edited; an accepted or
   dismissed one goes back with "Return to draft" / "Restore" first.
3. Two loaded processes: **"No, one is enough"** for a hand-written initiative. The
   AI draft keeps its own two-process rule.

## Approach

1. **`POST /solutions/{eng}/initiatives` and `PATCH …/{id}`**, consultants only.
   Name (not blank) and at least one process are required. A process must be
   loaded and enabled on the engagement, a function must be in its directory; on
   an edit, what the row already names stays allowed. Unknown ones are refused
   (422), not dropped. Both go through `normalize_initiative_item`, which gains
   `min_streams`, so links are built by one rule.
2. **Stale writes.** `PATCH` requires `expectedUpdatedAt` and answers 409 when the
   row changed. There is no older client, so no optional window. A row that is not
   a draft answers 409 too. An edit that changes nothing writes nothing.
3. **`edited_by_person`**, a new boolean column, says whether a person wrote or
   changed the content. `source` keeps saying where the row came from
   (`manual` for hand-written). Neither `source` nor `updated_at` can carry this:
   a status change moves `updated_at` as well. Existing rows get `false`: no
   screen could edit one.
4. **Redraft** deletes drafts where it is `false`. A new candidate with the name of
   a kept draft is left out and counted (`leftOut`), so the banner does not say
   that there was nothing to draft. If every candidate is left out, nothing is
   replaced. Rows are locked while they are chosen and edited, so an edit and a
   redraft that cross cannot lose the edit: either the edit is seen and kept, or
   it is answered 404.
5. **Screen.** "New initiative" beside the draft button, "Edit" on a draft card. One
   form, open in one place at a time, for name, summary, timing, processes,
   functions, effect by theme and the gaps it covers. Save answers under its
   buttons (PB-150). Drafting, opening another form, changing the process chip and
   leaving save first (PB-147 to PB-149). A form that cannot be saved keeps its
   text and says why; "Discard changes" is the way out.
6. **Wording** that says initiatives need two processes now says it of the AI draft
   only. The Dismiss dialog no longer says that the text cannot be edited.

**What this accepts.** A process link's role and step names are not editable: the draft
computes them, and a process added by hand reads "Included". Accepting a draft
and returning it is not an edit, so a redraft may still replace it. Two different
names for one idea are not recognised as the same. Back with a form that has no
name loses it, as PB-149 accepts for a failed save.

**Not here:** the mandatory rejection reason, and the wording of the status route's
403 and audit action (PB-061).

## Pillars

- P1 applies — owner-decided; this record precedes the code.
- P2 applies — reuses `normalize_initiative_item`, `stream_is_enabled`, `allowed_function_units` (was private to the teleology router), `useSaveOnLeave`, `StatusBanner` and the ui inputs; no package. Knowledge-graph impact is recorded in the review.
- P3 gap — PB-103, as for the rest of this router: no span per route.
- P4 applies — API, unit and browser tests red first; every new assertion mutated and restored.
- P7 applies — Pydantic V2 models; the new handlers are async with the DB in `asyncio.to_thread`; no `any`; client components.
- P8 gap — PB-103.
- P9 n/a — no orchestration.
- P10 n/a — the draft's model call and prompt are unchanged.
- P11 applies — typed text is stored and rendered as text; ids are validated on the server.
- P12 n/a — no credential.
- P13 applies — the AI draft's two-process 409 stays; no check is weakened. One test that pinned "cannot be edited" is changed because the sentence became false.
- P14 applies — the knowledge graph is rebuilt; a migration adds the column, and the suite builds its schema from migrations.
- P15 applies — "left out because you already have it" and "nothing to draft" are different messages; a hand-written, an AI and an edited AI card are labelled apart.
- P16 applies — a failed save keeps the form and its text, and the action that wanted it does not run; after a refused save, discarding reloads the list, so it shows the stored version or the load-failure screen.

## Deviations

none

## Dependencies

none

## Levers

- `out-of-order-and-repeated` — stamp on every edit; row locks between an edit and a redraft.
- `validate-on-the-receiving-side` — processes, functions, timing and themes are checked by the API.
- `consistent-auth-gates` — the same consultant check as the status route, behind the membership gate.
- `ambiguous-signals` — `edited_by_person` is its own field; `leftOut` is its own count.
- `no-double-submit` — the form is locked while it saves.
- `test-the-contract` — asserted through the routes and in a browser, read back through `GET`.
