---
status: active
scope:
  - apps/web/components/scope/vertical-process-matrix.tsx
  - apps/web/components/bpmn/bpmn-editor.tsx
  - apps/web/components/shell/app-header.tsx
  - apps/web/components/shell/app-breadcrumbs.tsx
  - apps/web/app/globals.css
  - apps/web/app/engagements/[id]/teleology/page.tsx
  - apps/web/app/engagements/[id]/alignment/page.tsx
  - apps/web/app/engagements/[id]/initiatives/page.tsx
  - apps/web/lib/shell-type.test.ts
  - apps/web/lib/nav-truth.test.ts
  - apps/web/lib/readable-screens.test.ts
  - apps/web/e2e/readable-screens.spec.ts
  - apps/web/lib/api/backend.ts
  - apps/web/lib/ontology/concept-form.ts
  - apps/web/lib/ontology/concept-form.test.ts
  - services/api/bpmn_utils.py
  - services/api/export_router.py
  - services/api/llm.py
  - services/api/llm_stub.py
  - services/api/agents_router.py
  - services/api/ontology_router.py
  - services/api/fuseki_client.py
  - services/api/handoff_router.py
  - services/api/tests/test_bpmn_step_names.py
  - services/api/tests/test_model_unavailable.py
  - services/api/tests/test_ontology_audit.py
  - services/api/tests/test_handoff.py
  - services/api/tests/test_llm_provider.py
  - services/api/tests/test_llm_stub.py
  - services/api/tests/test_credentials_from_env.py
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/UserManual.md
  - docs/OPERATIONS.md
  - docs/manual-test-script.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-170 to PB-176 — seven problems found while recording the demo

The owner approved this design on 2026-12-30, with all four recommendations below, to be built in two
local commits, screens first. Nothing is pushed without the owner's word.

## Owner's decisions, 2026-12-30

Each took the recommendation; the other way is kept for the record.

- **D1, diagrams in dark mode.** Recommended: the diagram keeps a light canvas in both themes. The other
  way is to recolour the diagram for dark mode. That needs overrides for the lines, labels, toolbar and
  menus of the diagram library, and a file that brings its own colours could still be unreadable.
- **D2, the path above the title.** Recommended: the path shows only true parents, so Target State, Gap
  Analysis and Initiatives read `Engagements › Globex Telecom`. The step bar shows the steps. This
  replaces the paths set in the step 4, 5 and 6 designs, which listed earlier steps as parents.
- **D3, the initiatives spreadsheet.** Recommended: use the words the initiative card already uses:
  `Written by hand`, `From alignment scores`, `AI draft`, each of the last two with `, edited` when a
  person changed it. Today the column says only `Person` or `AI draft`. Anyone filtering on `Person`
  must change the filter. The column is renamed from `Written by` to `Origin`.
- **D4, a data-model change that is saved but cannot be recorded.** The two live in different databases,
  so one can fail alone. Recommended: answer with an error that says the change was saved and the audit
  entry was not, and log the whole entry. The other way is to report success and only log it.

## Problem

Read on `9de006a`. Counted by SQL in `ots` and `ots_demo`: no comment, solution, initiative, target
state, evidence metric or audit entry holds `&amp;`, and no audit entry holds an old provider error. So
no data needs repair.

| Row | What the user sees | Cause |
|-----|--------------------|-------|
| PB-170 | Step 1: the pinned Telecom column covers its neighbour | `vertical-process-matrix.tsx:184,240` ask for a 256 px first column (`w-64`); `:197,297` pin the second at 256 px. A table may shrink a `w-64` cell. Measured in Chromium with a copy of the layout and 5 or 8 industries: the first column falls to 78 px and the second covers 178 px of the third |
| PB-171 | Step names show `&amp;` | `bpmn_utils.py:28` reads names from raw XML with a regex and never decodes them. 15 steps in 4 shipped files hold `&amp;`. The parser used with `include_lanes=True` decodes, so one function gives two answers. `ontology_router.py:444` decodes for itself |
| PB-172 | The AI provider's billing error is on screen | Five handlers in `agents_router.py` (267, 542, 1077, 1320, 1652) put the exception text in the 502 reply. A scheduled run stores the same text in the audit trail. `llm.py` also throws away the first provider's error, so nobody can see why it failed |
| PB-173 | Diagrams are almost unreadable in dark mode | bpmn-js draws in near-black, on a canvas that uses the dark card colour. Computed contrast 1.19:1; in light mode 15.23:1 |
| PB-174 | The path above the title names the wrong step | `app-header.tsx:41-47` hides the last item when it equals the title. `app-breadcrumbs.tsx` then shows the item before it as the current page, in bold and not clickable. Three pages also list earlier steps as parents. Other pages lose the link to the engagement the same way |
| PB-175 | Data-model changes are not in the audit trail | `ontology_router.py` never calls `record_audit`. Twelve routes change the graph: load or reload, add, change, remove, link and unlink a step, map and unmap a thesaurus concept, promote and demote a shared concept, link and unlink a goal |
| PB-176 | The spreadsheet calls rule-based initiatives "AI draft" | `handoff_router.py:425` looks only at `edited_by_person`, never at `source`. The card (`initiative-card.tsx:48-54`) looks at both |

**Found on the way:** the PDF export prints step names correctly only *because* of PB-171. reportlab reads
the text as markup and turns `&amp;` back into `&`. Fixing PB-171 alone would let a step name change the
page or break the export, so the export must escape step names in the same commit.

## Approach

1. **PB-170.** Both first-column cells get `min-w-64`, so the width the second column is pinned to is the
   width the first one has. Measured with the same copy: no gap and no overlap for 1, 2, 5 and 8
   industries at 760, 1024, 1440 and 1920 px, before and after scrolling.
2. **PB-171.** `extract_tasks` decodes names and ids with `html.unescape`, and its tag pattern steps over a
   `>` inside quotes. The regex stays: it also reads files a strict parser refuses. The second decoding in
   `ontology_router.py` goes, or a name that really contains `&amp;` would be decoded twice. The
   `&amp;` case in `llm_stub.py:85` goes. `export_router.py` escapes the step name.
3. **PB-172.** One function in `agents_router.py` turns `LlmUnavailable` into the 502 for all five handlers.
   It logs the cause and answers with one fixed sentence: "The AI model is unavailable, so nothing was
   drafted. Try again later, or carry on by hand." Status 502 stays. `generate_json` names both
   providers' failures in the exception, which now goes only to the log and to the command-line ingest.
4. **PB-173.** One colour, `--diagram-canvas`, set once to today's light card colour and not changed under
   `.dark`. `BpmnEditor` uses it, so both screens with a diagram are fixed. Light mode looks the same.
5. **PB-174.** `AppBreadcrumbs` is told whether the current page is in the list. When the header hides it,
   every remaining item with an address is a link and none is marked current. When it is shown, it gets
   `aria-current="page"`. The three step pages drop the earlier steps from their paths.
6. **PB-175.** One helper records a change after the graph write succeeded, in a thread. It compares the
   concept before and after, both already read by these routes, and records nothing when they are equal.
   The entry has the process, the concept's name and what changed, by name where the server knows it.
   Linking a step takes it from the concept that had it, so that entry names the other concept too; this
   needs one small read in `fuseki_client.py`. Actions are `ontology.<what happened>`. The audit screen
   and its CSV show any action, so they need no change.
   Added while building:
   - The 500 answer of D4 carries `saved: true`. Without it the add, save and remove buttons of the Data
     Model screen would say "your change may not have been stored" (`concept-form.ts`, `backend.ts`).
   - A load and a demotion were each two or three requests to Fuseki, so a failure in the middle left a
     change that nobody recorded. A failed reload even emptied the data model. Each is now one request.
   - When the graph cannot be read back after a write, the change is recorded: a needless entry is better
     than a change nobody can trace.
   - A reload on request is recorded even when it puts back what was there: a person replaced the model.
7. **PB-176.** One function in `handoff_router.py` gives the label from `source` and `edited_by_person`.

**Order:** two commits. Screens first (PB-170, 173, 174), then the API (PB-171, 172, 175, 176).

**Not here**
- Filling an unopened process with its starting concepts when somebody first views it is not recorded. No
  person decided it. Loading or reloading on request is recorded.
- PB-158, the other unescaped text in the PDF export, stays its own row. Only step names are escaped here.
- PB-052, the paths of Current Flow and Data Model that disagree on where the process item leads.
- Other raw error text: `connectors_router.py:409`, `agents_router.py:1263`, and unexpected errors in a
  scheduled run (`agents_router.py:1825`). They carry no provider account text. Named in the review.
- The rest of PB-081. Its row is updated to say that graph loading is done.

## Invariants

- I1 — in the Step 1 table the pinned column starts exactly where the first column ends, and covers no other column before scrolling
  - oracle: the boxes Chromium reports for the header cells, not the class names
  - cases: four window widths, before and after scrolling to the end, on a real engagement
  - enforcement: `readable-screens.spec.ts`, run by hand because CI runs no browser suite; and in `ci-web.yml` a check that every cell a `left-64` depends on has `min-w-64`
- I2 — a step's id and name read by `extract_tasks` equal what an XML parser reads
  - oracle: `xml.etree.ElementTree` over the same text
  - cases: generated names with `& < > " '`, accents, numeric codes and text that itself looks like `&amp;`; every shipped `.bpmn` file
  - enforcement: `test_bpmn_step_names.py`, in the API step of `ci-python-fastapi.yml`
- I3 — no reply and no audit entry contains any part of a provider's error, and the log contains both
  - oracle: random marker text raised by fake providers, searched for in the whole reply, the audit rows and the captured log
  - cases: all five drafting routes and a scheduled run; first, second and both providers failing
  - enforcement: `test_model_unavailable.py`, same CI step
- I4 — diagram lines and labels have a contrast of at least 4.5:1 with the canvas in both themes
  - oracle: the WCAG formula over the colours the browser computed
  - cases: light and dark, editable and read-only
  - enforcement: `readable-screens.spec.ts`, by hand; and in `ci-web.yml` a check that `.dark` does not redefine the canvas colour
- I5 — only the page on screen is marked current in the path, and every other item with an address is a link
  - oracle: the rendered HTML of the real components
  - cases: title equal to and different from the last item; one, two and four items; and the paths of the three step pages, which name no other step
  - enforcement: `readable-screens.test.ts`, in the unit step of `ci-web.yml`
- I6 — every route that changes a process's data model adds exactly one audit entry when the graph changed and none when it did not
  - oracle: a digest of the graph's triples before and after, against the number of audit rows
  - cases: all twelve routes, each done once, repeated, and refused; the list of routes is read from the router, so a new write route without a case fails; `validate`, the one POST that changes nothing, must add none
  - enforcement: `test_ontology_audit.py`, same CI step as I2
- I7 — the spreadsheet and the card give the same origin for the same initiative
  - oracle: the label text parsed from `initiative-card.tsx`
  - cases: every source the API writes, edited and not
  - enforcement: `test_handoff.py`, same CI step

## Pillars

- P1 applies — the owner asked for all seven on 2026-12-30 and for this design first. The owner approved it with D1 to D4 the same day.
- P2 applies — no new package. Reused: `record_audit`, `_require_class_scope`, `fetch_class`, the card's wording, `AppBreadcrumbs`. `agentsmith gate kg impact` lists nothing until code changes, so the readers were found by search: all 17 calls of `extract_tasks` outside the tests, all handlers of `LlmUnavailable`, all users of `BpmnEditor`, all pages with a path. The impact list is run on the staged change and its hash goes in the review.
- P3 gap — PB-103. No new model call or agent path; the API process still has no exporter for its spans.
- P4 applies — I1 to I7 written first and shown failing, then every new assertion mutated, with sha256 before and after. API suite in three shards; the browser suite alone, after restarting Fuseki.
- P7 applies — async routes with database work in `asyncio.to_thread` (PB-132); strict TypeScript; the installed Next.js guide is read before the page edits, as `apps/web/AGENTS.md` asks.
- P8 applies — the cause of a model failure goes to the API log with the drafting step's name. Today only two of the seven places log it.
- P9 n/a — no orchestration.
- P10 n/a — provider order and models are unchanged.
- P11 applies — step names are typed by people and come from imported files. They are decoded once on reading, escaped where the PDF reads markup, and rendered as text by React.
- P12 applies — account links and request ids stop reaching the browser and the audit trail. The log gets the exception text only; no request header or key is in it, and a test with a marker key checks that.
- P13 applies — no check, threshold or baseline is weakened. `shell-type.test.ts` asserts today's header code by name and changes with it. `test_handoff.py:338` expects `Person` and changes under D3.
- P14 applies — the knowledge graph is rebuilt. The shipped `.bpmn` files are read, not changed. The counts in `docs/review-levers.md` are measured again.
- P15 applies — "saved and recorded", "saved but not recorded", "nothing changed" and "refused" are four different outcomes. A model failure keeps status 502 and stays different from an empty draft.
- P16 applies — a failed graph write records nothing. A failed audit write follows D4. No migration and no data change, so reverting the commit restores the old behaviour.

## Deviations

none

## Dependencies

none

## Levers

- `grep-for-siblings` — all five AI handlers, both diagram screens, all pages with a hidden last item, all twelve graph writes.
- `one-verdict` — one decoding of step names, one model-unavailable answer, one origin label on the server.
- `pin-unremovable-duplicates` — the origin label exists in TypeScript and Python; a test parses the TypeScript.
- `validate-on-the-receiving-side` — the PDF escapes the step name where it enters markup.
- `failure-mode-visibility` — both providers' failures are logged; an audit entry that could not be written is said out loud.
- `out-of-order-and-repeated` — a repeated link is not a second audit entry.
- `test-that-cannot-fail` — the browser checks assert that they found the cells, lines and labels they measure.
- `docs-match-behaviour` — `UserManual.md` and `manual-test-script.md` change for the path, the spreadsheet column, the AI message and the audit trail. The git-ignored demo script loses its list of known flaws.
