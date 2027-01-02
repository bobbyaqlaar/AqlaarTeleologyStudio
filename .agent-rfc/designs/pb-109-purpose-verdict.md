---
status: active
scope:
  - services/api/db_models.py
  - services/api/main.py
  - services/api/org_themes.py
  - services/api/verdict_store.py
  - services/api/verdicts_router.py
  - services/api/inventory_store.py
  - services/api/inventory_router.py
  - services/api/ontology_router.py
  - services/api/teleology_router.py
  - services/api/alignment_router.py
  - services/api/initiative_draft.py
  - services/api/solutions_router.py
  - services/api/agents_router.py
  - services/api/handoff_router.py
  - services/api/llm_stub.py
  - services/api/migrations/versions/**
  - services/api/tests/**
  - apps/web/app/globals.css
  - apps/web/app/engagements/**
  - apps/web/components/teleology/**
  - apps/web/components/alignment/**
  - apps/web/components/initiatives/**
  - apps/web/components/inventory/**
  - apps/web/components/ontology/**
  - apps/web/components/review/**
  - apps/web/components/shared/**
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
# PB-109 — does it serve the purpose: a verdict on applications, platforms and business concepts

**Owner approval:** 2027-01-02, for all seven slices, with one change: the first internal value is called
"Internal - Experience", not "Internal technology".

## Problem

Step 4 of the journey is "test every application, platform, process and data asset against whether it serves the
purpose". Step 5 then ranks what to replace. Read on `d393b2c`, 2027-01-02:

- **a.** No application, platform or concept carries a verdict (`docs/UI_REVIEW_2026-12-04.md` F5). Since PB-108
  there is an inventory to attach one to.
- **b.** Step 5 orders by capture completeness, which is how much is written down (F7). `gap-priority.ts` does it for
  the screen, and `initiative_draft.py` for the initiatives drafted without a model (`GAP_SCORE` and the last sort).
  A well-documented function on an application that fails its purpose comes after every undocumented one, and gets no
  drafted initiative.
- **c.** There is no statement of the client's own purpose. Goals exist for a process, and for a function in it
  (`teleology_rows`).
- **d.** Goals and initiatives can name four business values: revenue, cost, customer experience, time to market.
  Work done for the client's own people and systems, for risk or for the brand has no place.
- **e.** Words a user reads still call capture completeness an alignment score: `initiative_draft.py` (the sentence,
  the name "Raise alignment…", the role "Alignment 30/100"), `handoff_router._origin`, `initiative-card.tsx`,
  `initiatives-workspace.tsx`, `model-source.ts` and `UserManual.md`. S8 renamed the score on the other screens only.

Row 14 of the review's table names a row kind in the goals matrix. That was written before PB-108. A matrix row holds
goals; a verdict is about a thing, so it gets a table of its own, as PB-108 left room for.

Measured the same day: the supplied data models have 9 to 173 concepts for a process, and no concept URI is in two
processes (1,271 URIs, 13 industries). The dev database has 45 engagements; 28 process rows have a goal, one each;
none is approved, and there is no function row. It is four migrations behind, so it holds no application yet.

## Owner's decisions, 2027-01-02

1. **Three levels.** A verdict is given at the level of the discussion: the client, a process, or a function.
2. **The client level** is a short purpose statement, and what the client wants for each business value.
3. **Who:** consultants at every level; a stakeholder for their own functions and for any process, as with the goals.
   Everybody in the engagement reads them. Who gave a verdict, and when, is kept and shown.
4. **The reason is always required.**
5. **A verdict names at least one business value.** Three *internal* values join the four: Internal - Experience,
   Enterprise risk management, Brand enhancement. The owner's example: securing systems with a post-quantum framework
   is needed for risk, and moves none of the four.
6. **The seven values are one list, everywhere the four are today:** goals, initiatives, AI drafts and both files.
7. **Step-5 order:** does not serve, partly, not judged yet, serves. Capture completeness orders within each.
8. **When levels differ,** the worst verdict decides, and the row says its level.
9. **The AI** reads verdicts when it drafts initiatives, may propose what an initiative replaces or changes, and may
   propose verdicts.
10. **When the goals change,** a verdict stays, is marked, and still counts.
11. **When the thing is removed,** its verdicts go with it, after a warning that says how many.
12. **Given on Target State only.** The Applications and Platforms lists and the concept details show them.
13. **Both files show them.**

**How I read answer 1.** A function level is one function in one process, because that is where its goals are. A thing
has at most one verdict at each level.
**How I read answer 5.** "Speed" is the existing value Time to market. The owner also said that an initiative "should
ideally" move a value, so an initiative that names none says so and can still be saved and accepted.
**How I read the change made on approval.** "Internal - Experience" is the name everywhere, written exactly so. I take it
as what the client's own people experience at work, their systems included, so internal technology work goes there. Its
description on screen and in the AI prompts says so, to keep it apart from Customer experience.
**How I read answer 8.** A row counts verdicts of its own level and above: a function row counts function, process and
client; a process-wide row counts process and client. Otherwise one function's verdict would always lift the
process-wide row too.
**How I read answer 9.** The choice was the last of a growing list, so it includes the two before it. A proposed verdict
is stored nowhere and counts for nothing until a person accepts it, as with every other AI draft here. Only consultants
ask for proposals, as today.

## Approach

### Seven slices, one commit each

| Slice | What | Usable alone because | It does not |
|---|---|---|---|
| **A** | Seven business values everywhere; the client's purpose on Target State; the initiative reminder | Internal experience, risk and brand can be stated, and the client's purpose is on the wall | give verdicts, or put the purpose in the document pack |
| **B** | Verdicts on applications and platforms, at three levels; the two lists show them; removal warns | Step 4 answers "does this serve it?" for what step 5 would replace | judge concepts, or change any order |
| **C** | Verdicts on business concepts; concept details show them; removal warns | The data model can be judged too | change any order |
| **D** | The step-5 order, the initiatives drafted without a model, and the words | What fails its purpose comes first. This is what the row was opened for | tell the model, or change the files |
| **E** | Document pack and spreadsheet | The client leaves with what fails and why | list what serves: it only counts it |
| **F** | The AI reads verdicts and proposes what an initiative replaces or changes | Drafts answer the verdicts | propose verdicts |
| **G** | The AI proposes verdicts | A long list gets a first pass | store or count anything nobody accepted |

Concepts come before the order, so that the order is written once for all three kinds. PB-109 is *In progress* from A
until G lands.

### A — business values and the client's purpose

1. **One list,** `org_themes.py`, with id, label and group; the ids of the three are `ix`, `risk` and `brand`. The
   request type, both AI schemas and the labels in the files come from it. `org-themes.ts` keeps its colours and
   descriptions; a test parses it against the Python list.
2. **No stored goal or initiative changes.** A missing value reads as "nothing stated", as an empty one does now.
3. **Screens.** The section is called "Business values", with the three under "Internal", on the goal editor and the
   initiative form. The matrix shows only the values in use, as now. Gap Analysis gets three narrow columns under a
   heading "Internal"; its table already scrolls sideways. Three colours are added to `globals.css`, from existing ones.
4. **Table `client_purposes`,** key `engagement_id`, removed with the engagement by the database: `statement`,
   `ambitions` (a list for each value), who changed it, when. No row means "not written yet". It is a table and not
   columns on `engagements`, so that writing it does not wait for, or overwrite, the settings.
5. **Routes** `GET` and `PUT /api/v1/verdicts/{eng}/purpose`. Consultants write. The statement is required, one
   paragraph, at most 500 characters. The write quotes the `updatedAt` it opened, or nothing when there was none;
   stale is 409. It can be rewritten but not emptied, because verdicts rest on it. Audit: `purpose.edited`, with the
   names of the fields.
6. **On Target State** it is the first section: the statement and the values stated. *Edit purpose* opens a dialog, so
   the goal editor and its saving (PB-147 to PB-149) are not touched. It has no approval of its own, and sign-off
   does not ask for it.
7. **The reminder:** an initiative with no value reads "No business value named" on its card and form.

### B — verdicts on applications and platforms

1. **Table `verdicts`:** id; engagement; `application_id` or `platform_id`; `stream_type` and `function_unit` (both
   empty for the client, the second empty for a process); `verdict` (`serves`, `partly`, `does_not_serve`); `reason`;
   `business_values`; `judged_against`; who (id, name, role); created; updated. The two ids are foreign keys with the
   engagement, `ON DELETE CASCADE`. Checks in the table: exactly one thing, no function without a process, a known
   verdict, a reason, at least one value. A unique index allows one verdict for a thing at a level.
2. **Used at a level,** one function in `verdict_store.py` for every reader. Function: the applications on its steps,
   and the platforms they run on. Process: the same over all its steps. Client: the whole inventory. It reads steps as
   the Gap Analysis evidence does, so both count the same things. A process that is not loaded, or is switched off, is
   not offered or counted.
3. **Routes,** `/api/v1/verdicts`, behind the membership gate. `GET /{eng}` sends every verdict with the current names.
   `GET /{eng}/level` sends one level: its goals, a version of them, and everything used there with its verdict.
   `PUT /{eng}` gives or changes one. `POST /{eng}/remove` takes one back to "not judged", after a dialog, and quotes
   its `updatedAt`.
4. **Permission** is the goals' own rule: `require_consultant` for the client, `require_edit_unit` for the others.
   Within it anyone may change another person's verdict; the audit trail keeps who changed what to what. A verdict
   changes no approval status, and an approved goal can still be judged against.
5. **Refused, 422:** a level with no goal or statement ("Write a goal first"), a thing that is not used at that level, a
   blank reason, no value or an unknown one. The reason is one line, at most 500 characters, without control characters.
6. **Goals changed.** `judged_against` keeps the goals as they were: statement, measure and target of each, or the
   client's statement and ambitions. Order, owner, horizon and current value are left out, because they are not the aim.
   Process gaps and ambitions are left out too: accepting an option adds to them. A verdict is marked when this differs
   from the goals now. Saving it again, also unchanged, is how a person says it still holds.
7. **The write quotes the version of the goals the person read.** If they changed meanwhile the answer is 409, so a
   verdict is never recorded against goals nobody had in view.
8. **Two people at once.** The write quotes the verdict's `updatedAt`, or nothing when there was none. Whoever is
   second gets 409 that names the first, and sees their verdict. Nothing is overwritten unseen.
9. **Locks, always in this order:** the goals (shared), the application or platform (shared), the verdict. A removal
   locks the application, then its verdicts go. Nobody holds a later one and waits for an earlier one.
10. **Removal.** The request says how many verdicts the person was told about. If there are more or fewer, it is 409
    with the number, and nothing is removed; an older screen that sends none gets the same answer. What blocks a
    removal today still does, and is checked first. The audit entry lists level and verdict of each.
11. **Used no more.** If a step stops naming an application, its verdict stays, is listed as "Not used here any more",
    and does not count. It can be taken back but not changed. It counts again when the step names it again.
12. **Target State** gets a section under the goals, "Does it serve this purpose?": a level picker (client, this
    process, each of its functions), the goals of that level, then Applications and Platforms with where they are
    used, the verdict, its reason, its values, who and when. *Judge* opens a dialog with three choices, none
    preselected, the reason and the seven values. Opening it saves open goal edits first, through the page's
    `saveThen`. A level without goals is listed and says what is missing; verdicts given before its goals were deleted
    still show there.
13. **Words:** "Serves", "Partly serves", "Does not serve", "Not judged yet". Loading, unavailable, nothing used here
    and not judged are four different things on the screen. Colour never stands alone.
14. **The Applications and Platforms lists** show each entry's verdicts, by level, read only.
15. **Audit:** `verdict.given`, `.changed`, `.removed`, with the thing, the level, and the verdict before and after. Not
    the reason: it can name a person, and decision 11 deletes it for good.

### C — verdicts on concepts

1. **Two columns:** `concept_uri` and `concept_stream`, the process whose data model holds it. The check for exactly one
   thing covers them. A concept can be judged for the client, for its own process, and for the function it belongs to.
   The client level lists the concepts of every loaded process that is switched on. If a concept moves to another
   function, its verdict for the old one is "Not used here any more" (B11).
2. **Names come from the graph** on each read, so a rename shows at once.
3. **If the graph cannot be read,** the section says "Business concepts could not be read" with Retry. Applications and
   platforms still work. It is never shown as "no concepts". The existing `fetch_graph_or_empty` hides the
   difference, so it is not used here.
4. **Removal** (PB-156) counts verdicts as in B10. The concept goes from the graph first, as now; then its verdicts go
   in the transaction that writes the audit entry. The graph and the database cannot share one, so a verdict given at
   the same moment goes too, or is left behind. Every reader drops a verdict whose concept is not in the graph, and an
   id is never used again, so it is never seen; it goes with the engagement.
5. **Long lists:** grouped by process, closed, with "12 of 173 judged"; a search box, and a switch "Not judged only".

### D — the step-5 order and the words

1. **One function gives a row's standing,** from what the row uses and the verdicts that count (reading of answer 8):
   *does not serve* or *partly* when any verdict says so; *serves* only when everything it uses is judged, every
   verdict serves, and the concepts could be read; otherwise *not judged yet*. A thing is judged when it has a verdict
   at any level that the row counts. The standing carries the cause, which is the thing and the level, the client's
   first and then by name, with "and 2 more"; and "12 of 31 judged". A row that uses nothing is *not judged yet* and
   says "Nothing to judge".
2. **The API orders the rows:** standing, then capture completeness, then function. The screen shows them as they
   come, and the prompts list them the same way. `gap-priority.ts` and its test go, and its cases move to the API's
   test. With no verdict the order is today's.
3. **Gap Analysis** gets the column "Purpose" before "Capture completeness", with the cause under it; the detail panel
   lists what does not serve or serves partly, with the reason and the mark "Goals changed", and links to Target
   State. The sentence above the table becomes: "What does not serve the purpose comes first, then what serves it
   partly. Among equals, the least documented comes first."
4. **Initiatives drafted without a model.** A function counts as weak when it is below 70 *or* something it uses does
   not serve or serves partly; two processes are still needed. They are ordered by standing, then score, then name.
   The sentence says which of the two it is. They name the failing thing in the text and do not fill in Replaces or
   Changes: "does not serve" does not say which. "Now" still means a score under 40, so a well-documented function
   that fails its purpose is drafted as "next", and a person moves it.
5. **Words.** Every sentence in (e) of the Problem says "capture completeness". No screen uses "alignment" for either
   measure: the verdict has its own four words. `score-vocabulary.test.ts` loses its exception, and covers `lib/` and
   the API's texts as well. Initiatives already accepted keep the sentence they were accepted with.
6. `_score_unit` gets the docstring line that plan S8 left: the total is capture coverage, and the verdict is PB-109's.

### E — the files

1. **Document pack:** the client's purpose after the title. Then "What does not fully serve the purpose": thing,
   level, verdict, reason, values, who and when, and "Goals changed since" where that is so. Only processes in scope.
   Then one line for each kind: how many serve, and how many nobody judged. The section says that verdicts are the
   judgement of the people named and are not part of the sign-off, because the rest of the pack holds only what is
   approved.
2. **Spreadsheet:** a column "Verdicts" after *Changes*: for each application the initiative names, its verdicts at the
   client level and in the initiative's processes, with the level. The reasons are in the pack.
3. If the graph cannot be read, the pack says that concepts are missing from it.

### F — the AI reads verdicts and proposes what to replace

1. The prompt of *Draft initiatives with AI* gets the verdicts that are not "serves", with their reasons and values, and
   the ids they belong to.
2. A drafted initiative may say what it replaces or changes, and why in the note. The API keeps an entry only when the
   application is still in the inventory and is judged *does not serve* or *partly* for the client, or in a process of
   that initiative or a function in it. This ends the wait in PB-108's decision 9. Anything else is dropped and
   written to the log. Repeats are dropped.
3. It is a draft: the card says "AI draft", a person accepts, edits or dismisses it, and a new draft replaces it unless
   a person changed it. An application that it names cannot be removed until then, as in PB-108 B6.

### G — the AI proposes verdicts

1. *Propose with AI*, for consultants, for one level and one kind. Only what nobody has judged there is sent, 40 at a
   time, with "40 of 173" on the screen. The model gets names, where each is used, origin, age, and the goals; never
   the contact.
2. Each proposal is a verdict, a reason and values, marked "Proposed by AI". *Accept*, *Edit* and *Dismiss* are per
   proposal; there is no "accept all". Accepting is the same `PUT` as in B, with the same checks.
3. A column `proposed_by_ai` is added. An accepted one reads "Proposed by AI, accepted by …" on screens and in the pack.
4. A proposal that names something else, repeats one, or lacks a reason or a value is dropped, and the screen says how
   many. If the model is unavailable the screen says so, and nothing is made up in its place.

### Migrations, and an engagement from before

A adds `client_purposes`; B `verdicts`; C two columns and a wider check; G one column. None touches a stored row. An
engagement from before has no purpose and no verdict: its order, its drafts and its files are as today, except for the
words in D5 and the new empty columns.

Going back drops those tables and columns, and what was entered is lost: `OPERATIONS.md` § 5.3 says to back up first, in
each slice. An internal value on a goal or initiative stays stored; the older version does not show it on a goal, shows
its id on an initiative's card, and drops it when somebody edits that initiative's values (`fieldsToSave` keeps only
the values it knows).

### Not here

Full goals or an approval for the client's purpose; a verdict on a process or a function itself; a history of earlier
reasons; verdicts in the workshop slides, Reality or the engagement PDF; verdicts in *Bridge gaps with AI*; a stepper
or sign-off that waits for verdicts; comments on a verdict; PB-158 and PB-177.

## Invariants

- I1 — every business value is offered, stored and written everywhere one can be named, and no goal or initiative that exists changes (slice A)
  - oracle: the seven ids and labels typed by hand in the test; a digest by SQL of `teleology_rows` and `initiatives` before and after
  - cases: each value alone and all seven, through the goal, purpose and initiative routes and, from B on, the verdict route; both AI schemas, the pack and the spreadsheet; rows that hold no, some and all of the first four
  - enforcement: `test_business_values.py`, in the API step of `ci-python-fastapi.yml`; `org-themes.test.ts`, in `Unit (npm test)` of `ci-web.yml`
- I2 — a stored verdict has one thing that exists, one level, a known verdict, a reason and at least one known value, and no thing has two at one level
  - oracle: SQL that joins `verdicts` to `applications` and `platforms`; for concepts, a SPARQL query against the graph
  - cases: generated bodies over each field missing, blank, repeated, unknown, too long and with control characters; direct inserts, to show that the table refuses them too
  - enforcement: `test_verdicts.py`, in the API step
- I3 — who may write at which level is the same as for the goals of that level; every member reads
  - oracle: a table of role, level and route, written by hand
  - cases: consultant, stakeholder in and out of scope, a lower recorded role, not a member; each level; each route
  - enforcement: `test_verdicts.py`, same step
- I4 — a refused request writes nothing, and none touches another engagement
  - oracle: a digest by SQL of every table before and after
  - cases: every refusal in B5, B7, B8, B10 and C4, and another engagement's application, platform, concept, process and function
  - enforcement: `test_verdicts.py`, and `test_business_values.py` for the refusals in A5, same step
- I5 — two writes at once never lose one unseen: the second is told, and what is stored is what one person sent
  - oracle: the stored row read by SQL, compared with the two inputs
  - cases: two first verdicts, two changes, a change beside a take-back, a verdict beside a change of the goals, and a verdict beside a removal, each in both orders with the first transaction held open
  - enforcement: `test_verdicts.py`, same step
- I6 — a verdict is marked "Goals changed" exactly when the aim at its level differs from the one in view when it was given
  - oracle: a table of edits and the expected mark, written by hand
  - cases: each field of an objective changed alone; reordered, added, removed and put back; gaps, ambitions and status changed; an accepted option; each level
  - enforcement: `test_verdicts.py`, same step
- I7 — removing a thing removes exactly its verdicts, and only when the person was told their number (for a concept, apart from one given at the same moment, C4); no reader shows or counts a verdict whose thing is gone
  - oracle: SQL counts for each thing before and after; the text of every answer and file searched for the removed thing
  - cases: none, one and several verdicts; a number too low, too high and not sent; a verdict left behind for a concept; a deleted engagement, by the database's own catalogue
  - enforcement: `test_verdicts.py` and `test_inventory.py`, same step
- I8 — with no verdict, the step-5 order and the initiatives drafted without a model are those of `d393b2c`, apart from the words
  - oracle: what `gap-priority.ts` and `initiative_draft.py` of `d393b2c` answer for the same reports, recorded once as a fixture by running them
  - cases: 500 generated reports: one to six processes, zero to eight functions, every score from 0 to 100, ties, and processes of the client's own
  - enforcement: `test_step5_order.py`, same step
- I9 — with verdicts, no row stands above one with a worse standing, and no row reads "Serves" while something it uses is unjudged or could not be read
  - oracle: a reference written from decisions 7 and 8 that lists every thing, level and verdict, with no code of the change
  - cases: generated rows, things and verdicts over the three levels and three kinds; verdicts of another process, of another function, and on things used no more; the graph down
  - enforcement: `test_step5_order.py`, same step
- I10 — no word a user reads mixes the two: capture completeness is never called alignment or a verdict, and a verdict is never shown as a number
  - oracle: a list of forbidden phrases, and the allowed words for each, typed in the test
  - cases: every `.ts` and `.tsx` under `app`, `components` and `lib`; the answers of the alignment, initiative and handoff routes; both files; the prompts
  - enforcement: `score-vocabulary.test.ts`, in `Unit (npm test)`; `test_step5_order.py`, in the API step
- I11 — what a model says becomes a verdict only through a person's request, and a proposed replacement names only what people judged as failing
  - oracle: a digest by SQL of `verdicts` around each AI route; SQL that joins the drafted applications to `verdicts`
  - cases: model answers with unknown, removed, repeated, already judged and another engagement's ids, a thing judged "serves", a missing reason or value, instructions inside a name, and no answer
  - enforcement: `test_verdict_drafts.py`, same step
- I12 — a reason, a statement and a name are text wherever they are shown
  - oracle: the text read back from the PDF and the spreadsheet, compared with what was typed
  - cases: `<b>`, `&`, a leading `=`, `+`, `-` and `@`, quotes and 500 characters; right-to-left text in the spreadsheet and on screen only, because the pack's built-in font has no such letters today
  - enforcement: `test_handoff.py`, same step

## Pillars

- P1 applies — owner-decided on 2027-01-02; this record precedes the code, and the owner approved it that day, before any code.
- P2 applies — no package. Reused: `gate_engagement_access`, `require_consultant`, `require_edit_unit`, `record_audit`, `Note` and `named_ids` from `inventory_store.py`, `OrgThemeSection`, `RemoveDialog`, `StatusBanner`, `WorkspaceLoadSwitch`, `DenseSurfaceChrome`, `StreamChipBar` and the shape of the inventory dialog. `kg impact` lists nothing before a change, so the importers of each file were read from the graph itself, and the users of the four values by search. It is run again on the first staged change of each slice.
- P3 gap — PB-103: the API process exports no spans.
- P4 applies — each slice writes its invariants first and shows them failing, then mutates every new assertion, with sha256 before and after. One mutant for each business value, each verdict and each standing. The browser suite gains a spec for A to D and G. API suite in three shards and once in one process, with each new file also run after `test_connector_write_gate.py`; the browser suite alone, after restarting Fuseki. C and D time the client level and Gap Analysis before and after, on five generic processes (599 concepts).
- P7 applies — Pydantic V2 models; async handlers with database work in `asyncio.to_thread` (PB-132); strict TypeScript without `any`; the installed Next.js guide is read before a page changes.
- P8 gap — PB-103, as P3. The audit trail records every change.
- P9 n/a — no orchestration.
- P10 gap — PB-103: slice G adds a model call and F a longer prompt, both through the existing `generate_json`, which is not behind a gateway or a tenant `models.yaml`. A to E add no call.
- P11 applies — statements, reasons and names are typed by people. They are bounded on the way in, escaped in the PDF, guarded against formulas in the spreadsheet, shown as text by React, and given to the model as data. The model's answer is held to the ids, verdicts and values that were sent.
- P12 applies — no credential. A reason can name a person: it is in no audit entry, and is deleted with the thing or the engagement. Reasons that are not "serves" go to the AI provider from slice F on, as goals do today; the owner accepted that on 2027-01-02. The owner contact goes to no model.
- P13 applies — no check gets weaker and no baseline rises. `score-vocabulary.test.ts` loses its exception and covers more files. The cases of `gap-priority.test.ts` move to the API's test before the file goes.
- P14 applies — the stub model reads score lines from the prompts, so `test_llm_stub.py` runs with each new prompt. Tests that pin the four values, the old sentences or the CSV header change in the slice that changes them. The knowledge graph is rebuilt and staged; counts in `docs/review-levers.md` are measured again.
- P15 applies — not judged, nothing to judge, could not be read, not used any more, goals changed and refused are different answers with their own words. An unknown verdict, value, level or id is refused and never stored.
- P16 applies — each write is one transaction, so a failure leaves nothing. If the graph is down, applications and platforms can still be judged, no row claims to serve, and the document pack says what is missing (the spreadsheet names applications only). If the audit entry of a concept's removal fails, the answer says so, as today (PB-175); its verdicts are then left and never shown.

## Deviations

none

## Dependencies

none

## Levers

- `one-verdict` — the standing of a row is computed once, in the API. The screen, the drafts and the prompt read it.
- `one-catalog`, `pin-unremovable-duplicates` — one list of values; the TypeScript copy is held by a test that parses it.
- `ambiguous-signals`, `failure-is-not-a-result`, `aggregates-name-their-scope` — "Serves" needs everything judged; every count says of how many.
- `out-of-order-and-repeated`, and `lock-what-you-decide-on` from AgentSmith's design checklist — the write quotes the verdict and the goals it was made on.
- `irreversible-needs-confirmation` — the number of verdicts is checked by the API, not only shown by a dialog.
- `consistent-auth-gates` — the goals' own rule, as one table of roles and levels.
- `no-double-submit` — *Save* is off while it saves, and a repeat is refused as stale.
- `stale-data-is-labelled` — "Goals changed since this verdict".
- `validate-on-the-receiving-side` — routes and table both refuse; the files escape where they write.
- `grep-for-siblings` — every user of the four values and every sentence with "alignment", also in the API's texts.
- `implemented-not-invoked` — every route has a screen that calls it in the slice that adds it.
- `keyboard-and-screen-reader-operable`, `works-at-real-viewport-sizes` — the dialog and a list of 173 are checked in the browser at 1280 and 1600 wide, in light and dark.
- `matches-the-existing-component-language` — the section and the dialog follow the inventory's.
- `two-owners-two-cadences` — an older screen that removes something with verdicts is answered, not obeyed.
- `docs-match-behaviour` — `SPECS.md`, `UserManual.md`, `manual-test-script.md` and `OPERATIONS.md` change in the slice that changes them.
- Build loop, from AgentSmith's `docs/build-loop-playbook.md` on `origin/main`: `split-by-measured-cost`,
  `narrow-locally-broad-in-ci`, `rebuild-dont-add`, `one-command-before-push`, `dont-redo-finished-work`.
