---
status: active
scope:
  - services/api/db_models.py
  - services/api/bpmn_utils.py
  - services/api/system_catalog.py
  - services/api/inventory_store.py
  - services/api/inventory_router.py
  - services/api/main.py
  - services/api/process_router.py
  - services/api/agents_router.py
  - services/api/connectors_router.py
  - services/api/alignment_router.py
  - services/api/reality_router.py
  - services/api/gaps_router.py
  - services/api/export_router.py
  - services/api/engagements_router.py
  - services/api/solutions_router.py
  - services/api/handoff_router.py
  - services/api/llm_stub.py
  - services/api/migrations/versions/**
  - services/api/tests/**
  - apps/web/app/engagements/**
  - apps/web/components/inventory/**
  - apps/web/components/bpmn/**
  - apps/web/components/process/**
  - apps/web/components/workshop/**
  - apps/web/components/ask/**
  - apps/web/components/alignment/**
  - apps/web/components/reality/**
  - apps/web/components/initiatives/**
  - apps/web/components/settings/**
  - apps/web/components/people/**
  - apps/web/components/shared/**
  - apps/web/components/engagements/**
  - apps/web/lib/**
  - apps/web/e2e/**
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/SPECS.md
  - docs/OPERATIONS.md
  - docs/UserManual.md
  - docs/manual-test-script.md
  - docs/DemoScript.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-108 — a client's applications and platforms, and what an initiative does to them

**Owner approval: 2027-01-01**, in the session that wrote this record. Slice A is built there; B and C wait for
sessions of their own.

## Problem

Step 5 of the journey is "build this instead of that", and the product cannot record "that".
Read on `12d7173`, and in the dev database, on 2026-12-31:

- **a.** The only list is `apps/web/lib/constants/systems.ts`: 18 vendors. A client's own application
  can only be "Custom / in-house". `agents_router.py` holds a second copy of the ids.
- **b.** `InitiativeRow` has no field that names an application.
- **c.** `PATCH …/elements/{id}` stores any text as a system. Nothing checks it.
- **d.** Reality, the alignment panel, the engagement PDF and four AI prompts use the raw id
  (`sap-erp`), not the name. With ids made for a client's own applications that would be unreadable.
- **e.** Four writes read all step tags, change them and store them all without a lock: tagging
  (`process_router`), AI tag drafts and AI map edits (`agents_router`), connector import
  (`connectors_router`). Two at once can lose a tag. Read in the code, not reproduced yet.
- **f.** The dev database has 29 tagged steps in 28 of 45 engagements, all `salesforce`.

## Owner's decisions, 2026-12-31 and 2027-01-01

1. **Old tags:** each vendor a client already uses becomes an entry in its inventory. Tagged steps do not
   change. The vendor list stays as suggestions; "Custom / in-house" is no longer offered.
2. **Applications and platforms are two separate lists**, two tables and two screens.
3. **Age** is an exact date, with a mark that it is approximate when people are not sure.
4. **Owner** is both: a function from the directory, and a free-text contact.
5. **Who:** consultants do everything. A stakeholder can add an application while tagging a step they may
   edit, and cannot edit or remove one.
6. **Removing** something that is still named is refused, and the answer lists what names it.
7. **A step names applications only.** An application runs on any number of platforms, or none.
8. **An initiative replaces or changes** one or more applications. A change can be about some features
   only, so it can say which. Both files show it.
9. **The AI does not fill it in yet.** That waits for PB-109.

**How I read answer 7.** A step that runs directly on a platform (ServiceNow, say) needs that platform in
the Applications list too, entered by hand and marked as running on it. The two entries are separate.
**How I read answer 8.** The owner spoke of applications only, so an initiative names no platform. Moving an
application to a new platform is a change to that application.

## Approach

### Three slices, one commit each

| Slice | What | Usable alone because |
|---|---|---|
| **A** | Applications: table, vendor list moved to the API, step tags checked, names everywhere, locks, the Applications screen | A client's own application can be recorded and put on a step |
| **B** | What an initiative replaces and changes: form, card, detail, spreadsheet, document pack | The portfolio says "build this instead of that" |
| **C** | Platforms: table, screen, and "runs on" for an application | Both lists are complete; PB-108 closes |

B comes before C because it is what the row was opened for. PB-108 is *In progress* until C lands.

### A — applications

1. **Table `applications`**, key `(engagement_id, id)`, removed with the engagement by the database
   (`ON DELETE CASCADE`). Columns: name, owner function, owner contact, origin (`bought`, `built`, or empty),
   in use since (a date), approximate (yes/no), created, updated. Empty means *not known*. The columns
   `platforms` will share are in one mixin.
2. **Ids.** One picked from the vendor list keeps the vendor's id (`salesforce`), so no step is rewritten.
   One typed by a person gets `app-<random>`. The key includes the engagement, so an id of another
   engagement finds nothing.
3. **Migration.** For every engagement, one entry per distinct tag on its steps, named from the vendor list,
   or by the tag itself when it is not in the list. `custom` becomes an entry named "Custom / in-house" that
   can be renamed; its steps follow. The step tags are not touched. The names are frozen in the migration.
4. **One vendor list**, `services/api/system_catalog.py`. `systems.ts` and `SYSTEM_IDS` go. The API sends the
   suggestions a client does not have yet.
5. **Names are unique** in one engagement, ignoring case, by a unique index; 409 names the one that is there.
   A typed name that is a vendor's takes the vendor's id. Names and contacts are one line, trimmed, at most
   120 characters, without control characters.
6. **Routes**, `/api/v1/inventory`, behind the membership gate: `GET /{eng}` (every member),
   `POST /{eng}/applications`, `PATCH` and `DELETE /{eng}/applications/{id}` (consultants). An edit quotes the
   `updatedAt` it opened; stale is 409.
7. **Tagging a step.** Each id must be in the inventory, already on that step, or in the vendor list, which
   adds it. A new field, `newApplication: {name, primary?}`, adds a client's own and tags the step in one transaction
   (`primary` puts it first, which the workshop shows as the main one),
   so a stakeholder can add only through a step they may edit. Anything else is 422. The field name
   `systems` stays, so an older screen keeps working, also with `custom`.
8. **Locks.** The four writes in (e) lock the process row before they read the tags. A tag then takes a share
   lock on each application it names, in id order. A removal locks the application, then looks for uses. So a
   tag that is first is seen by the removal, and one that is second finds the application gone and is refused.
   The process row is always locked before the application, and a removal locks no process row: no deadlock.
9. **Removal** counts steps that are in the diagram now, whatever their type, in every process, also one that
   is switched off. A
   tag left on a step that has gone does not count, as in PB-156. If undo brings such a step back, its tag
   reads "Removed application" and can be taken off.
10. **Owner function** must be in the engagement's directory, and counts as use of that function, so the
    existing rule refuses to delete the function.
11. **Names, not ids:** Reality, alignment, the PDF (escaped, because it reads markup), the audit trail's
    tagging entry and the AI prompts get names from one function in `inventory_store.py`.
12. **AI step tags** choose from this client's applications and the suggestions. The model gets ids and names,
    never the owner. A proposal that names something removed since is shown and accepted without it.
13. **Screens.** *Settings & Governance → Applications*, built like *People*: list, add, edit, remove with a
    dialog that says it cannot be undone. A member who is not a consultant reads it. Loading, unavailable and
    "No applications yet" are three different states. One picker, used by the step panel and the workshop
    slide: this client's applications, then suggestions, then "Another application…" with a name field. Ask
    offers the client's own first. The word on screen becomes "application".
14. **The workshop slide keeps the other tags.** Its "Primary system" control replaces the whole list today,
    so choosing one drops the rest. It will change the first and keep the others.
15. **Audit:** `application.added`, `.edited`, `.removed`, also when tagging adds one. An edit records which
    fields changed, not the contact, which can be a person's name.
16. **Age in words:** "In use since 14 Mar 2009 (17 years)". Approximate shows the year only, "since about 2009
    (about 17 years)", because the day and month are not reliable then. Whole years; under one is "less than a
    year". A date after today or before 1950, and the mark without a date, are 422. "Today" allows for time zones;
    1950 is before any business software, so an earlier year is a typing mistake.

### B — initiatives

1. **`applications` on an initiative:** a list of `{applicationId, effect, note}`; `effect` is `replaces` or
   `changes`; the note says which features, and is optional. An application is in it once. A JSON column like
   the others on that row, empty for existing ones.
2. **Written by people only,** in the existing create and edit, with the same share lock as a tag. An unknown id
   is 422. An edit marks the draft as a person's, so a new AI draft keeps it, as it does today. The ids go through
   the function that checks a step's (A7), so a suggested vendor is added when the initiative is saved, in the
   same transaction. The note is one line, at most 500 characters.
3. **Reply carries the current name,** so a rename shows at once, also on accepted initiatives.
4. **Screen:** the form adds an application, then "Replaces" or "Changes" and "What changes". The card shows
   both in one line each; the detail shows them beside *Consolidates*, with the note. Neither effect is
   preselected: saving asks for it. "Another application…" puts the name in the client's list at once, also when
   the form is then discarded, because the client has it either way; the form says so.
5. **Files:** the spreadsheet gets *Replaces* and *Changes* after *Combines options*. The document pack's
   portfolio table gets an *Applications* column.
6. **Removal** (A9) also counts every initiative that names the application, whatever its status. The answer
   says that an accepted or dismissed one must go back to draft first.

### C — platforms

1. **Table `platforms`** with the mixin; `platform_ids` on `applications`. Same rules, routes and screen as A,
   from the same store, router and components with the list as a parameter. Every platform gets `plat-<random>`:
   there is no list of platform vendors, so nothing is suggested, and a vendor's name typed here is only a name.
   One name can be in both lists, because the two entries are separate (answer 7). `GET /{eng}` sends both lists.
2. **"Runs on"** is ticked in the application's dialog. A platform is refused removal while an application runs
   on it; same lock order. None ticked reads "Platform not known". An unknown id is 422. The ids are stored once
   each, in one order, so ticking the same ones in another order changes nothing. The answer to a refused removal
   lists the applications.

### Room for PB-109

Ids are stable and belong to one engagement, so a verdict can be stored in a table of its own that names an
application, a platform or a concept. Nothing is added for it here.

### Not here

PB-109; PB-158 (only the new names are escaped); a cost field; retiring an application; copying a platform
into Applications; the AI proposing what to replace; importing an inventory from a file; owner, origin and
age in the exported files.

## Invariants

- I1 — every tag on a step in a stored diagram names an application of that engagement, except on a step that was deleted and brought back after its application was removed (A9)
  - oracle: SQL that expands the tags and joins them to `applications`; no code of the change
  - cases: generated tag sets over all 18 vendor ids, unknown text, blanks and repeats, before the migration; then each of the four writers beside a removal, in both orders
  - enforcement: `test_inventory.py`, in the API step of `ci-python-fastapi.yml`
- I2 — two writes to step tags at the same moment both remain
  - oracle: the stored JSON read by SQL, compared with the two inputs
  - cases: each of the four writers as the second one, started while a tag holds its transaction open; a pair is safe when its second writer locks before it reads
  - enforcement: the same test file and CI step
- I3 — the migration changes no step tag, and no fact is invented
  - oracle: a digest of `process_states` by SQL before and after; the vendor names read from `systems.ts` at `12d7173`, kept as a fixture
  - cases: the generated databases of I1; owner, origin and date are empty on every new entry
  - enforcement: the same test file and CI step
- I4 — a refused request writes nothing, and no request touches another engagement
  - oracle: a digest by SQL of every table, before and after
  - cases: role by route by reason (not a member, out of scope, unknown id, another engagement's id, duplicate name, stale, in use), from a table written by hand
  - enforcement: the same test file and CI step
- I5 — wherever a step or an initiative names an application, a reader sees its current name
  - oracle: the text of the answers and files, searched for `app-` ids, and for names typed with `<b>`, `&` and a leading `=`
  - cases: Reality, alignment, PDF, spreadsheet, document pack, audit entry and each AI prompt, before and after a rename
  - enforcement: `test_inventory.py` and `test_handoff.py`, same CI step
- I6 — a deleted engagement leaves no row in any table that names an engagement, except the audit trail
  - oracle: the tables and columns from the database's own catalogue
  - cases: an engagement with entries added by hand, by tag and by migration, and with initiatives and platforms as they land
  - enforcement: `test_inventory.py`, same CI step
- I7 — not known is never shown as zero, as blank or as exact
  - oracle: a table of dates and expected sentences, written by hand
  - cases: each field empty and filled; dates around a birthday, a leap day, today, and approximate or not
  - enforcement: `inventory.test.ts`, in `Unit (npm test)` of `ci-web.yml`
- I8 — every application that an initiative names is in the inventory of its engagement, and is named once (slice B)
  - oracle: SQL that expands `initiatives.applications` and joins it to `applications`
  - cases: create and edit beside a removal, in both orders; each status; unknown, repeated and another engagement's ids
  - enforcement: `test_inventory.py` and `test_initiative_authoring.py`, same CI step
- I9 — every platform that an application runs on is in the inventory of its engagement, and is named once (slice C)
  - oracle: SQL that expands `applications.platform_ids` and joins it to `platforms`
  - cases: add and edit beside a removal, in both orders; unknown, repeated and another engagement's ids, and an application's id
  - enforcement: `test_inventory.py`, same CI step

## Pillars

- P1 applies — owner-decided on 2026-12-31 and 2027-01-01; this record precedes the code and was approved on 2027-01-01.
- P2 applies — no package. Reused: the People screen's shape and dialogs, `StatusBanner`, `WorkspaceLoadSwitch`, `Select`, `record_audit`, `gate_engagement_access`, `require_edit_element`, `_write_content`. `kg impact` reads a change and lists nothing before one, so the readers were found by search: every use of `systems`, `SYSTEM_CATALOG`, `SYSTEM_MAP`, `element_meta` and `consolidates`. It is run again on the first staged change of each slice. One JSON column with row locks was chosen over link tables, because step tags are JSON already and two mechanisms would need two removal checks.
- P3 gap — PB-103: the API process exports no spans, and these routes add no model call.
- P4 applies — I1 to I9 written first and shown failing, then every new assertion mutated, with sha256 before and after. The browser suite gains a spec per slice. API suite in three shards; browser suite alone after restarting Fuseki.
- P7 applies — Pydantic V2 models; async handlers with the database work in `asyncio.to_thread` (PB-132); strict TypeScript without `any`; the installed Next.js guide is read before the new pages.
- P8 gap — PB-103, as P3. The audit trail records every change.
- P9 n/a — no orchestration.
- P10 applies — no new model call. The step-tag prompt changes its list of choices; provider order and models do not.
- P11 applies — names and contacts are typed by people. They are bounded and single-line on the way in, escaped in the PDF, guarded against formulas in the spreadsheet, shown as text by React, and given to the model as data in a list whose answers are checked against the inventory.
- P12 applies — no credential. The contact can be a person's name: it goes to no model, no exported file and no audit entry, and is deleted with the engagement.
- P13 applies — no check or baseline is weakened. Step tags become stricter. `closed-lists.test.ts` reads the list from the API's shape instead of the deleted file, with the same assertion.
- P14 applies — the knowledge graph is rebuilt and staged. The stub model reads step lines from the prompts, so `test_llm_stub.py` is run with the new prompts. Test counts in `docs/review-levers.md` are measured again.
- P15 applies — not known, none, unavailable, removed, refused and in use are different answers, each with its own words and status. An unknown id is refused, never stored.
- P16 applies — each write is one transaction, so a failure leaves nothing. If the inventory cannot be read, the step panel says so and offers Retry, and tags are not offered. Going back to the older version keeps the tags, but a client's own application then shows as its id; `OPERATIONS.md` says so.

## Deviations

none

## Dependencies

none

## Levers

- `one-catalog` — the vendor list had two copies; it has one.
- `out-of-order-and-repeated` — a tag beside a removal, two tags at once, the same vendor picked twice, a stale edit.
- `validate-on-the-receiving-side` — the API checks each id; the PDF escapes and the spreadsheet guards where they write.
- `grep-for-siblings` — all four writers of step tags and all readers of the raw id, not only the panel.
- `ambiguous-signals` — "not known" is stored as empty and said in words; approximate is never shown as exact.
- `irreversible-needs-confirmation` — removal asks first, and is refused while something names it.
- `consistent-auth-gates` — one table of roles and routes, tested whole.
- `two-owners-two-cadences` — the field `systems` and the id `custom` are still accepted from an older screen.
- `matches-the-existing-component-language` — the screens follow People; one picker everywhere.
- `implemented-not-invoked` — every route has a screen that calls it in the slice that adds it.
- `docs-match-behaviour` — `SPECS.md`, `UserManual.md`, `manual-test-script.md` and `OPERATIONS.md` change in the slice that changes them. Slice A's commit also corrects `handoff.md` (`origin/main` and its CI) and the browser reading in `reviews/demo-findings.md`.
- Build loop, from AgentSmith's `docs/build-loop-playbook.md` on `origin/main`: `split-by-measured-cost`
  (API shards), `narrow-locally-broad-in-ci`, `rebuild-dont-add` (knowledge graph), `one-command-before-push`,
  `dont-redo-finished-work`.
