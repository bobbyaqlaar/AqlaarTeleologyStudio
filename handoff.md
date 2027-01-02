# Handoff — aqlaar-teleology-studio

**Date:** 2027-01-02
**Branch:** `main`
**HEAD:** the commit that carries this file (PB-109 slice A, seven business values and the client's own purpose).
Before it: `8a2d199` (documents only: PB-109's design, approved by the owner on 2027-01-02), `d393b2c` (documents only: what slice C's push settled, and PB-177 filed), `fc63a14` (PB-108 slice C, a client's platforms and what an application runs on), `6ae76e7` (PB-108 slice B, what an initiative replaces or changes), `86d4d6c` (the owner's: CI runs AgentSmith 4.1.4), `e89f6cf` (four of slice A's tests, repaired for CI), `8ebd28a` (PB-108 slice A, a client's applications), `12d7173` (PB-171, PB-172, PB-175 and PB-176, four API defects found while recording the demo), `93f4733` (PB-170, PB-173 and PB-174, three screen defects), `9de006a` (PB-140, a template pack is cloned into an engagement), `dfdf477` and `058783f` (AgentSmith 4.1.3), `ad4af1d` (PB-105, step 7 signs off and hands off), `52fce62` (PB-157, the demo users keep their ids), `ab1e20c` (PB-166, a row is reached only through its own engagement), `0415da8` (PB-165, two writes at once), `fefda49` (PB-164, two first visits at once), `9a986b8` (PB-156, removing a business concept), `47a641b` (PB-160, the picker hides people after 12 months), `8f08b72` (PB-163, test databases of their own), `1ab3479` (PB-139, the participants screen), `8faf320` (PB-155, the stored data model), `747bdb6` (plan S16, adding a business concept), `8e17820` (PB-110, initiatives by hand), `35a5bb0` (PB-126, the curated alignments), `adc346a` (PB-154, a deploy needs the web CI), `73db057` (PB-153, the deploy switch), `bfad28b` (PB-152, the signed-out deep link), `a3804e2` (PB-113, the type errors and the production build), `2c17ef7` (PB-151, the sign-in tests), `158a329` (PB-150, the message beside the buttons), `a8d17e4` (PB-149, leaving saves too), `ad3a716` (the sample client is Zenith Tech), `2ec1310` (PB-148, every action saves first), `965a042` (PB-147 and PB-144, the open editor), `b488af9` (PB-146, the rest of the row), `1052ebd` (PB-143, objectives), `0da9728` (PB-142, e2e), `36dc57e` (PB-141), `146cc00` (PB-129).
**Remote:** `origin/main` was at `8a2d199` when this was written (read after `git fetch`, 2027-01-02).
What is ahead of it, measure and never copy: `git rev-list --count origin/main..HEAD`.
**Do not push unless asked.**

**CI runs again** (since 2026-12-30). The repository is public for now, so GitHub's
billing limit no longer stops it; the owner makes it private just before launch.
`12d7173` passed all three: AgentSmith gates, CI: Web and CI: Python/FastAPI (read
with `gh run list`). `8ebd28a` passed the first two and **failed the third**: four new tests
passed in three shards and not in one process, as CI runs them. `e89f6cf` repaired the tests, and
it, `86d4d6c`, `6ae76e7`, `fc63a14`, `d393b2c` and `8a2d199` passed all three (on `fc63a14` the API suite is 982 passed, 2 skipped, as here).
CI never runs the e2e suite.

**CI is green on GitHub, first time ever (`791f4ed`, read with `gh run
view`):** AgentSmith gates ✅, CI: Web ✅ (271 unit tests), CI: Python/FastAPI
✅ — ruff, knowledge graph, RFC gate, **API suite 495 passed**, evals and
security. It took four pushes: a CI pin to a tag that never existed (PB-135),
outputs from an older AgentSmith (PB-136; the owner upgraded this machine to
4.1.2), nine tests that needed tables an empty database lacks (PB-137), and a
credential sweep that read this machine's working tree (PB-138).

**Two things that stay off or hollow by design:**

- **CD: Production Deploy** is skipped until the owner sets the repository
  variable `DEPLOY_PRODUCTION_ENABLED` to `true` (PB-153); staging has its own.
  It used to fail after every green CI, because nothing is set up to deploy: no
  `DEPLOY_COMMAND`, no GCP credentials, no root `Dockerfile`. Switched on
  without `DEPLOY_COMMAND` it still fails (PB-070), and it needs the web CI
  green for the same commit (PB-154).
- The eval suites pass as **not gradable** — there are no datasets — so they
  prove nothing yet.

**Archived on that run:** PB-047, PB-048, PB-049, PB-050, PB-100 (built in
November, open only because GitHub had never run them). What they left unbuilt
was **PB-139** (a screen for participants, landed 2026-12-28) and was
**PB-140** (pack clone, spec step S7; landed 2026-12-30).

**The owner answered eight open questions on 2026-12-20** (§ 5): seven rows are
now **Decided** and ready to design, and review passes on four older records
were asked for. **PB-120, PB-134 and PB-123 landed** the same day: the lint
ratchet is 14, not 543; every drafting reply's `source` type is what the API
sends; and every process-state reply carries its write stamp.
**PB-129 landed on 2026-12-25**: the e2e suite runs on a deterministic stub, and
one opt-in test covers the real ollama path. The demo journey now passes every AI
step (the slowest measured **2.53s**, against 206.2s) and stops at its Review
step, on test assertions the product has moved past.
**PB-141 landed on 2026-12-25**: "Draft with AI" on Target State works again,
after answering 422 to everyone since 2026-11-23.
**PB-142 landed on 2026-12-25**: the e2e `chromium` project has no
failure (8 passed, 2 skipped, 0 failed), and
the PDF and audit steps were reached for the first time.
**PB-143 and PB-146 landed on 2026-12-25 and 2026-12-27**, on the owner's answers:
"Draft with AI" adds to a row and removes nothing from it.
**PB-147, PB-144, PB-148 and PB-149 landed on 2026-12-27**: every action on Target
State, and leaving it, saves the editor's unsaved changes first, and the editor is
always on the stream the page shows. **PB-150** the same day: Save, Submit, Approve,
Reject and Reset answer directly under their buttons. **PB-151** the same day: the
nine sign-in tests pass (they fail with 401 on a Keycloak container older than the realm file).
**PB-113's type errors** the same day: 37 → 0, the web app builds for production, and CI builds it.
**PB-152** the same day: on a production build, a direct link says *Sign in required* (HTTP 401), *You cannot see this* (403) or *Could not load engagement* (500) instead of blaming the app.
**PB-126** on 2026-12-28: the 30 curated APQC → eTOM links can be promoted, on the ontology screen too.
**PB-110** the same day: a consultant writes an initiative by hand and edits a draft one, and a new AI draft keeps both.
**Plan S16** the same day: a consultant adds a business concept, and "Save concept" works (it had answered 400 since the first commit).
**PB-155** the same day: the data model survives a Fuseki restart. It is stored in the dataset `ots-tdb2`; backup and restore are in OPERATIONS § 5.3a.
**PB-139** the same day: a consultant manages an engagement's people under **Settings & Governance → People**, the last consultant is protected, and the lower of the sign-in role and the recorded role applies.
**PB-160** on 2026-12-29: the participant picker leaves out people who have not signed in for 12 months, until they do; opening an engagement now counts as being seen, not only the list.
**PB-156** the same day: a consultant removes a concept they added, under **Data Model → Details**. While anything links to it the answer lists what does, and nothing is removed.
**PB-164** the same day: two people can open a new engagement at the same moment; one of them used to get *Couldn't load this workspace*.
**PB-165** the same day: two people can add the same function, draft the goals or change the steps at the same moment; loading the baseline twice at once no longer doubles the steps.
**PB-166** on 2026-12-30: a step, variable, method or actor of another engagement can no longer be changed, deleted or used by its id.
**PB-157** the same day: `alex` and `jordan` have fixed ids in the realm file, so recreating the Keycloak container no longer takes them off their engagements.
**PB-105** the same day: step 7 is **Sign-Off & Handoff** at `/handoff`. It says whether the work is signed off and gives a document pack (PDF) and the accepted initiatives (CSV; `.xlsx` would need a new package).
**PB-140** the same day: a consultant clones a published template pack into an engagement, through the API only (owner). No real pack can be cloned yet: all 13 are drafts whose licence nobody has verified.
**PB-170, PB-173, PB-174** the same day: the Step 1 table no longer covers a column, diagrams can be read in dark mode, and the path above the title shows only what the page is inside.
**PB-171, PB-172, PB-175, PB-176** the same day: a step name shows `&`, a provider's own error stays in the API log, every change to a process's data model is in the audit trail, and the initiatives file says where each one came from in the card's words.
**PB-108 slice A** on 2027-01-01: a client's applications have a list (**Settings & Governance → Applications**), and process steps name them. The vendors already on steps are in it. Upgrading runs migration `w170e7f8a9b0`; going back is in OPERATIONS § 5.3.
**PB-108 slice B** on 2027-01-02: an initiative says which applications it replaces or changes, on its form, card and detail, in the spreadsheet and in the document pack. Only people write it. An application that an initiative names cannot be removed. Upgrading runs migration `x180f8a9b0c1`; going back loses what was entered (OPERATIONS § 5.3).
**PB-108 slice C** the same day, and with it PB-108: a client's platforms have a list of their own (**Settings & Governance → Platforms**), and an application says under **Runs on** which of them it runs on. A platform that an application runs on cannot be removed. Upgrading runs migration `y190a9b0c1d2`; going back loses what was entered (OPERATIONS § 5.3).
**PB-109 slice A** the same day: there are seven business values, the three new ones under *Internal* (*Internal - Experience*, *Enterprise risk management*, *Brand enhancement*), on goals, initiatives, Gap Analysis, both files and in the AI prompts. Target State starts with the client's purpose, which consultants write. An initiative that names no value says so and is not held up. No stored goal or initiative changed. Upgrading runs migration `z200b0c1d2e3`; going back loses the purposes (OPERATIONS § 5.3).
**Next:**
**PB-109 slice B**, in a session of its own: verdicts on applications and platforms, at the level of the process, the function or the whole engagement. The record is `.agent-rfc/designs/pb-109-purpose-verdict.md`, approved by the owner on 2027-01-02 for seven slices, A to G (does an application, a platform or a concept serve the purpose). Slice A is built; B adds to its router, `services/api/verdicts_router.py`, and its section names. The four review passes fit anywhere, and so does PB-177 (in a low window the top of a workshop slide cannot be reached). PB-130's remaining half is the owner's (size the Docker VM,
OPERATIONS § 2.4a; it is still 4 GB).

**Progress at a glance: [`docs/BURNDOWN.md`](docs/BURNDOWN.md)**, with charts, the
current status by band, and a check that prints `burndown: MATCH` or names the
drift. All 16 plan slices are landed.

This revises the 2026-12-12 handoff, which replaced the 2026-12-10 (`65ef233`) one wholesale. The plan's S1–S15
are landed; everything since has been one backlog row per commit, and S16, each with its
own design and review record.

---

## What landed since `65ef233`

| Commit | Row | What, and the measurement that mattered |
|--------|-----|------------------------------------------|
| `917d945` | PB-124 | Every test talks to a **local** model or to nothing. `OTS_LLM_PROVIDER=ollama` routes `generate_json` to a local daemon with **no fallback**, so a run cannot bill a hosted, closed-weights call. Both hosted keys were live in `.env` and the suite had working credentials; **no test depended on one** — with both emptied it still read 438 passed |
| `31592ab` | PB-125 | A slow promote no longer looks like one that did nothing. The filed diagnosis was **wrong** and the record says so: the trace shows the `seeds/promote` POST **sent** with status `-1`. `resolve_concept_exact_match` was scanning all 17 thesauri (`schema` sorts 16th) to answer a lookup in a 1,091-byte graph — **12.9 MB** of TTL at up to 60s an upload. Cold **7.4s → 0.2s**. The four thesaurus actions now go through one runner where no exit is silent |
| `d4747e0` | PB-127 | The server says **which** concept is promoted (`promotedConcepts`), so `Demote` stops guessing; two banner slots by author, so a background job's failure can no longer overwrite your own action's result; and seven more handlers got the 8-second notice |
| `d15b743` | PB-128 | Thirty bare timeout literals across nine files became five named budgets in `apps/web/lib/testing/budgets.ts`, each carrying its measurement. **Only `MODEL_STEP` moved** (120s → 300s against a measured 206.2s). **It did not make the suite green** — see § 4 |
| `e4b7538` | PB-130 | **Measured, not guessed:** the e2e stall is **host memory**, not the API. The hosted Anthropic fallback **did** hold the event loop for the whole call (ticker ran 0 times in 2.0s); it now uses `AsyncAnthropic`, and `test_llm_event_loop.py` fails if any model path stalls the loop. API 468 → **470** |
| `385856c` | PB-131 | `gaps/analyze` no longer discards its reply. The schema now carries the prompt's bound (`maxItems`), so the live route went from 341s returning `heuristic` to **81.1s returning `heuristic+ollama` with 6 suggestions**. Initiative drafting got the same bound. Both fail-open routes log the cause. Claude receives the bound as a description, because `anthropic.transform_schema` raises on this API's type lists. **And API startup disabled 40 module loggers** through alembic's `fileConfig`, so no warning had reached an operator on a running API. Fixed in `migrations/env.py`. API 470 → **483** |
| `163e6d8` | PB-132 | **No `async def` touches the DB on the event loop any more.** Measured with a held table lock: an inline read froze the API's loop for 4.13s; after, 0.03s. 27 functions moved to `asyncio.to_thread` (17 self-contained blocks; the 9 process-model routes through a split `_build_response`; `run_due`). `main.lifespan` is exempt. `test_event_loop_db.py` enforces it statically and behaviourally. API 483 → **489** |
| PB-133 commit | PB-133 | **The screen says when the model did not answer.** `aiGapService` dropped `source`; the gap drawer now reads it through `lib/ai/model-source.ts::modelWasUnavailable` and renders three states (not analysed / *No gaps found.* / *AI unavailable* in the collapsed header plus a `role="status"` note). Initiative drafting's banner is a **warning** whenever the model did not answer, including the zero-candidate case that used to read like a result. `DraftInitiativesResult.source` lied (`"claude" \| "openrouter"`), which was a `tsc` error: **38 → 37**, ratchet lowered. Unit 254 → **266**; 47 mutations; API unchanged |

| `7bfc965` | PB-120 | **The lint ratchet counts source only.** `eslint.config.mjs` ignores `.next-sso-required/**`, Playwright's second Next dist dir. With that dir reproduced lint read **691** errors; after, 14 with it present. The 543 baseline was **never** the source's count: `cc6f513`, where it was read, lints at 14 in a clean worktree. `eslint_errors` **543 → 14**; CI's lint step, run by hand, exits 0 at 14 and 1 at 13. `lib/testing/lint-ignores.test.ts` asks ESLint whether every configured dist dir is ignored. Unit 266 → **269**; 7 mutations |

| `21e4674` | PB-134 | **Three drafting replies typed with what the API sends.** `generate_json` under `ollama` measured returning `source='ollama'`; `draft-teleology`, `bridge-gaps` and `draft-bpmn-edits` pass it through. Their web types said `"claude" \| "openrouter"` (two) or `string` (the sibling); a reader `switch`ing on `"ollama"` was **TS2678**. Now `ModelProvider`, from `MODEL_PROVIDERS` in `lib/ai/model-source.ts`, and `model-source.test.ts` parses `llm.py`'s `generate_json` so the lists cannot drift. `tsc` 37 unchanged; unit 269 → **271**; 9 mutations |

| `35bf1c7` | PB-123 | **One `ProcessStateModel` builder, and the stamp is required.** Measured live: `apply-bpmn-edit` answered `updatedAt: None`, and a save quoting it was accepted (last-write-wins). Now `ProcessStateModel.from_row` is the only builder (both private copies deleted) and `updated_at` is required. `test_process_state_stamp.py`: on the live DB the edit's stamp is the row's, a save quoting the pre-edit stamp is 409 and the edit's is 200; an AST sweep finds no other construction. API 489 → **492**; 13 mutations |
| `ed5e1ee` | PB-135 | **CI could not start.** The first push's Python and gates workflows failed at setup on a missing `@v3.0.0` tag. All 16 AgentSmith pins and `providers.json` move to `v4.1.2` (ranges `^4`), inputs and outputs checked at that release; 5 rule files re-rendered (the 4.0 `runtime/` → `agentsmith/` rename, nothing else). `test_every_agentsmith_pin_is_the_declared_release` holds all 17 to one release. API 492 → **493**. Not pushed |
| `13bbfae` | PB-136 | **CI's last two failures were version skew.** On `ed5e1ee` the graph and six rule files, made by AgentSmith 4.0.1, failed 4.1.2's `kg check` and `rules check`, and the API tests were skipped. With this machine on 4.1.2 both are regenerated by the provider and both checks pass locally. Not pushed |
| `2e37a12`, `2f80f98` | PB-137 | **The suite builds its own schema.** CI's first API run: 482 passed, 11 failed; nine because their tables did not exist on an empty database (reproduced locally: 9 failed). `conftest.py` runs `init_db()` once, as `main.lifespan` does; `test_fresh_database.py` runs a DB module against a new empty database. Empty-database suite: **495 passed** |
| `791f4ed` | PB-138 | **The credential sweep reads what git tracks.** Two CI failures came from the sweep reading this machine's working tree, where the owner's uncommitted `.claude/launch.json` edit holds `ots:ots`; the tracked file holds none. Both tests read the index now; `.claude/launch.json` leaves `EXEMPT`; a staged credential is still caught |
| `30b7463` | PB-130 | **Fuseki's heap capped at `-Xmx1g`**, compose and CI, the owner's remedy, measured (`.agent-rfc/measurements/pb-130/`). The image default was `-Xmx4G` and the dataset is in-memory. 192m fails (OOM), 256m is slow, **512m stalled Fuseki ~19s under a model call**; 1g bounds it at ≈1.1 GB. Today's runs did not reproduce PB-130's original stall, so it is **not shown fixed**: PB-130 is In progress. The Docker VM size is the owner's (OPERATIONS § 2.4a). API 495 → **496** |
| PB-129 commit | PB-129 | **The e2e suite runs on a stub model.** `OTS_LLM_PROVIDER=stub` answers from the ids in each agent's own prompt; every sentence starts with `[stub]`. **Before it, `stub` and any typo selected the hosted, billed chain**; now an unknown value, or `stub` outside a dev profile, stops the API from starting. `MODEL_STEP` 300s → 30s against a measured 2.53s. `chromium`, serial: **4 passed, 4 failed in 5.5 min**, none of the four on an AI step (PB-142). One opt-in live ollama test, passed in 58s. API 496 → **541** (+1 skipped), unit 271 → **272** |
| `36dc57e` | PB-141 | **A route was bound to a helper.** `_draft_context_industry` sat between the decorator and `draft_teleology`, so the button got `422 Field required`, and the route had no consultant check. Moved; now 200, and 403 for a stakeholder. `test_route_handlers.py` reads all 90 router routes (no other was wrong) and must equal OpenAPI's 91 operations. **If it fails on a new route:** the handler is private, does not declare a path parameter, returns another type than `response_model`, or, for an agent route, is not named after its path. 25 mutations. API 541 → **549** (+1 skipped) |
| `0da9728` | PB-142 | **The e2e suite's four red specs were wrong, not the product.** The stepper assertion names the two ticked steps instead of counting four. `addParticipant` (`e2e/lib/api.ts`) puts the stakeholder on the engagement; without it every call is 404. PDF and audit trail measured for the first time: both work, and their assertions now read the file and the approval's own row. `chromium`, serial: **8 passed, 2 skipped, 0 failed** in 3.9 min. 12 mutations. Test files only |
| `1052ebd` | PB-143 | **A draft goes beside the objectives already there.** `draft_teleology` wrote `goals` only, so the screen showed none of it and the score read text nobody saw; a row with a goal and no objective lost the goal. One function now owns both fields. 17 mutations. API 549 → **552** (+1 skipped) |
| `b488af9` | PB-146 | **A draft goes beside everything on the row.** Gaps, ambitions (also those added by an accepted solution) and org themes were replaced. `teleology_router.add_draft` is the one place a draft touches a row. 24 mutations. API 552 → **554** (+1 skipped) |
| `965a042` | PB-147, PB-144 | **A draft saves the open editor first, and the editor is on the right row.** The page holds the edits with their row; `lib/teleology/open-row.ts` computes the open row from the active stream. New e2e spec, 4 tests. 21 mutations. Unit 272 → **276** |
| `2ec1310` | PB-148 | **Every action on Target State saves unsaved edits first.** One `saveEdits` in `teleology-workspace.tsx`, used by submit, approve, reject, reset, add row, moving and drafting; if it fails the action does not run. 5 new e2e tests, 15 mutations |
| `a8d17e4` | PB-149 | **Leaving Target State saves unsaved edits.** `lib/navigation/use-save-on-leave.ts`: links are held until the save is in, Back saves on the way out, reload and close ask. 4 new e2e tests, 12 mutations |
| `158a329` | PB-150 | **Target State answers beside the button that was clicked.** The banner state has a `place`: under the editor's buttons for save and status changes, the top for the rest. 1 new e2e test, 8 mutations |
| PB-151 commit | PB-151 | **The sign-in tests wait for a way in before choosing one**, use two distinct names, and expect the deep link's own wording. Test files only; 9 passed, 3 mutations |
| `a3804e2` | PB-113 | **The web app builds for production.** `next build` exited 1 on 37 type errors and no CI job ran one. Now 0 errors, ratchet 0, a blocking `npm run build` step. The errors hid crashes on `custom-*` processes in the presenter, the agent schedule and the field map, and Ask buttons with no text. 4 new tests, 8 mutations. 14 lint errors stay open |
| `bfad28b` | PB-152 | **A direct link says what is wrong.** `requireEngagement` sorts the failure on the server, because production redacts it before `error.tsx`. 401 and 403 through Next's experimental `authInterrupts` (owner's decision), an outage by a fixed `digest`. New `npm run test:e2e:production`: 7 failed, 2 passed before; 10 passed after |
| `73db057` | PB-153 | **A deploy that is not set up is skipped, not failed.** One repository variable per environment switches it on; the PB-070 refusal stays behind it and now has a test |
| `adc346a` | PB-154 | **A deploy needs the web CI too.** It started on the Python CI alone. `.github/scripts/require-ci-success.sh` asks for the web CI's run on the same commit first, and refuses unless it succeeded |
| `35a5bb0` | PB-126 | **The curated APQC → eTOM links work.** Declaring the concepts alone moved 0 of 30, because `apqc` is asked first and has no match; the resolver now also asks `alignments`. 34 links → 30, one per concept (owner). The API sends `promotableConcepts` and the ontology screen offers Promote for those. Since PB-155 a changed thesaurus file is loaded again by itself |
| `8e17820` | PB-110 | **A consultant writes and edits an initiative.** `POST` and `PATCH` (stamp required, 409 when stale or not a draft), **New initiative**, **Edit** on a draft. Measured first: an AI draft deleted every draft, hand-made ones too; now it keeps what a person wrote or edited (`edited_by_person`). One process is enough by hand. 71 mutations. API 575 → **598**, unit 284 → **289**, e2e 32 → **40** |
| `747bdb6` | plan S16 | **A consultant adds a business concept.** `POST …/classes`; the server makes the URI and the ingest shapes check it. A name is refused if any process of the engagement has it (owner), in the write itself, so two people cannot both add it. **"Save concept" had never worked** (invalid SPARQL). The engagement's own functions are accepted, and a Fuseki that does not answer is 503. Unsaved text is saved before another concept is opened, before validating and on leaving. Opened **PB-155** and **PB-156**. API 598 → **630**, unit 289 → **294**, e2e 40 → **47** |
| PB-155's commit | PB-155 | **The data model survives a Fuseki restart.** New dataset `ots-tdb2`, TDB2 on the `fuseki-data` volume; 0 of 181 triples kept before, 181 of 181 now, SIGKILL included. A thesaurus is loaded again when its file changes, a template never. Subtype checks read the engagement's own graphs. Graphs of audited deletes are cleared at API start. Tests use `ots-test-<pid>` and `ots-e2e`. **Never run three whole API suites at once here**: it OOM-killed Fuseki. API 630 → **641**, unit 294 → **295**, e2e 47 |

Rows opened by that work and still open: **PB-130** (now
owner-only), **PB-145**. PB-120, PB-123, PB-131, PB-132, PB-133 and PB-134 are archived.
Rows archived: PB-118, PB-119, PB-122 (by `5b9be61`), PB-125, PB-127, PB-128.

---

## 1. The environment, and the one thing that will bite first

### 1.1 You need a `.env`; `ollama` only for real drafts under test

`.env` at the repo root is gitignored, exists on this machine, and is filled.
Without it nothing starts: `services/api/fuseki_client.py` raises at import on
`FUSEKI_USER`. PB-119 moved every credential there and `.env.example`
documents all of them.

`OTS_LLM_PROVIDER` takes `hosted` (or unset), `ollama` or `stub`. Anything else
stops the API from starting (PB-129).

- **`ollama`** is what `services/api/tests/conftest.py` (assigned, not
  `setdefault`) and the pytest step of `ci-python-fastapi.yml` select, with **no
  fallback**. The suite itself needs no daemon: the one test that calls it,
  `test_llm_live_ollama.py`, is skipped unless `OTS_LIVE_OLLAMA=1`, and the run
  then prints `LIVE OLLAMA TEST: NOT RUN`. To run it: `ollama serve` with
  `qwen3:4b` pulled (or `OTS_OLLAMA_MODEL`).
- **`stub`** is what both API `webServer` entries of
  `apps/web/playwright.config.ts` select. No daemon, no key, no fallback. It
  starts only when `ENVIRONMENT` is a dev profile (`auth._DEV_PROFILES`).
- **If you reword a drafting prompt, the stub can stop reading it.** It then
  raises, naming what it could not find, and `test_llm_stub.py` fails. Update
  `services/api/llm_stub.py`; do not make it return an empty list.
- The daemon's address lives in `apps/web/config/endpoints.json` under
  `services.ollama.url` (PB-118: env var, then file, then an error). **Never add
  a literal.** **Dev is untouched** and still uses the hosted chain.

### 1.2 The local model is slow, which is why e2e no longer uses it

Measured on this machine with `qwen3:4b`:

| Call | Time |
|------|------|
| `POST /api/v1/agents/{eng}/draft-initiatives` | **206.2s** (`200`, `source: heuristic+ollama`) |
| `POST /api/v1/agents/{eng}/{stream}/draft-ontology-links` | **195.3s** |
| `POST /api/v1/gaps/{eng}/{stream}/analyze` | **79.0s** |
| `GET /api/v1/engagements/{eng}/progress` — **while one of the above runs** | **40.8s** (1.5–1.9s idle) |

That last row is **PB-130** and it is § 4. On the stub the same calls read
0.6–2.3s, 3.6–29.0s and 0.1–3.9s. The slow end of `draft-ontology-links` is
Fuseki's thesaurus searches, not drafting, and the journey does not wait for it
(`.agent-rfc/measurements/pb-129/`).

---

## 2. Tests and the gates

`docs/review-levers.md` § Repo gates is the authoritative, current list. The
figures, re-measured 2027-01-02 with PB-109 slice A:

| Gate | Reading |
|------|---------|
| Unit — `cd apps/web && npm test` | **350 passed** |
| API — `uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests` | **1,044 passed, 2 skipped** (the opt-in live ollama and Fuseki restart tests) |
| `npx tsc --noEmit` | **0 errors**, and the ratchet is 0 (PB-113) |
| `npm run build` in `apps/web` | exit 0; a blocking CI step since PB-113 |
| `npm run lint` | **14 errors, 7 warnings** against a committed baseline of **14** (PB-120); the residue is PB-113's |
| `bash .githooks/process-gate kg check` | green — 549 files, 279 guardrails, 1,680 edges |
| ruff, as CI pins it — `uv run --with "ruff==0.15.20" -- ruff check .` and `ruff format --check .` | clean, 222 files formatted |

**Two things that will give you a wrong reading if you skip them.**

1. `rm -rf apps/web/.next/dev/types apps/web/.next-sso-required` before any
   `tsc` reading: `tsconfig.json` includes both dirs' generated types. Lint no
   longer needs it — since PB-120 it ignores `.next-sso-required/**`.
2. A bare `pytest` at the repository root collection-fails (no `psycopg`). Use
   the `uv run` form above, and bring up `docker compose up -d postgres fuseki`
   first — Postgres on **5434**, Fuseki on **3030**. Without them a cold machine
   reads "service down", not "code broken".

**E2E.** Playwright 1.61.1 under `apps/web`, projects `chromium` and
`sso-required`. **No CI job runs it.** Since PB-128 every wait length comes from
`apps/web/lib/testing/budgets.ts`:

- `UI_SETTLE` 30s, `API_WRITE` 30s, `BASELINE_LOAD` 90s, `SSO_CALLBACK` 15s,
  `MODEL_STEP` 30s, and `testTimeoutFor(modelSteps)` for the per-test timeout.
- `budgets.test.ts` fails if a bare literal returns to any `.ts` under `e2e/`,
  if `playwright.config.ts` stops deriving its own, or if `MODEL_STEP`
  leaves the range from the stub's 2.53s to a real model's 79.0s. **Do not raise a budget without a measurement**;
  that test exists to stop it.
- The two specs calling `runDemoRecordingFlow` set
  `test.setTimeout(testTimeoutFor(MODEL_STEPS_IN_DEMO_FLOW))` = 360s, and the
  helper refuses to start without it.
- **Reading, 2027-01-02, both projects, `--workers=1`: 84 passed in 5.8 min** (PB-109 slice A; 77 in 9.0 min with PB-108 slice C; 75 in 15.5 min on a busy Mac with slice B.
  71 in 6.2 min with slice A; in the run before that one
  Fuseki was slow and then OOM-killed again, PB-130, and `consultant-flow` failed; start that container fresh and let
  it answer quickly first. 69 in 11.5 min with PB-175; 8.3 min with PB-170; 66 in 7.8 min with PB-140; 47 in 10.6 min with PB-155; 13.5 min with plan S16; 40 tests with PB-110).
- **Reading, 2026-12-27, `--project=chromium --workers=1`: 22 passed in 4.1 min, and the 2 `sso-login` tests passed on their own**
  (PB-150; 21 passed, 2 skipped with PB-149). An earlier run the same day lost
  `seed-promote` to Fuseki being OOM-killed (PB-130), so restart that container
  before a full run. `sso-login` skips
  when Keycloak is down; when it is up it needs `OTS_E2E_SSO_PASSWORD_ALEX` and
  `_JORDAN` in the shell (they are in `.env`), or it fails. **The sign-in
  tests, `sso-login` and `sso-required` together: 9 passed** in 33.7s (PB-151).
- **`npm run test:e2e:production`** (`playwright.production.config.ts`, PB-152) is
  its own suite on a production build: 10 passed, no Docker service needed. The
  dev server cannot show what it checks. No CI job runs it yet.
- **`tsc` errors only under a generated dist dir are a broken file, not yours.** Playwright's `sso-required`
  server, stopped mid-write, can leave `.next-sso-required/dev/types/routes.d.ts`
  cut short; `tsc` then stops at its syntax errors (it said 19). The next e2e run
  rewrites it.
- **Only the creator is on a new engagement.** A spec with a second person adds
  them with `addParticipant` (`e2e/lib/api.ts`), or every call is a 404.
- **A green e2e run proves nothing about a real model.** That is
  `test_llm_live_ollama.py`.

---

## 3. Traps, in the order they bite

1. **A hand-started API makes e2e fail at its first AI step.** Playwright reuses
   it, with whatever `OTS_LLM_PROVIDER` it has, and the journey demands
   `(stub)`. The failure message says so. Stop the API on port 8000 first.
2. **One `next dev` per directory.** A second Next process on the same dist dir
   aborts with "Another next dev". Kill the PID it names.
3. **Playwright reuses a running API** (`reuseExistingServer: !process.env.CI`).
   If you started `uvicorn` by hand, the suite uses **your** process — so it
   runs whatever code that process loaded, not what is on disk. Restart it after
   editing Python, or kill it and let Playwright start its own.
4. **Do not edit files under `apps/web` while a Playwright run is in flight.**
   The dev server hot-reloads them into the middle of the run and the reading is
   worthless. Snapshot by hash, revert, measure, restore, re-verify.
5. **`py-spy` needs root on macOS**, so you cannot dump a hung API's stacks.
   Use the trace's `*.network` files instead — status `-1` means "never
   completed", and that is how both PB-125 and PB-130 were found.
6. **A mutation must demand something FALSE.** Weakening an assertion and
   watching it pass proves nothing; PB-124's Pass 1 records 27 mutations that
   had to be redone for exactly that.
7. **`agentsmith gate session-start` cannot be run by hand** — it wants a neutral
   gate event on stdin. The SessionStart hook's output is the readable form.
8. **The stop gate blocks the turn until the review record exists and the work
   is committed.** Plan to finish a slice inside the turn.
9. **Fuseki's container can stop under you.** `docker ps`; one test read
   `httpx.ConnectError` for that reason alone. On 2026-12-25 it was OOM-killed
   during e2e runs (PB-130) and pages simply never loaded; again on 2026-12-27,
   twice, the second time during the third e2e session since its restart; and on
   2026-12-28, when three API suites ran at once by mistake. `docker start
   ots-fuseki-1`; its data is stored and comes back (PB-155).

---

## 4. PB-130 · measured, and what is left

Full numbers: `.agent-rfc/designs/pb-130-model-call-stalls-api.md`. The
harness fires four probes a second:

- `GET /openapi.json`: the event loop only;
- `GET …/progress`;
- Fuseki, queried **directly**;
- Postgres, queried **directly**.

It also samples `ps`, `vm_stat` and the load average. It is not in the repo.
Rebuild it from the design record if you need it.

- **Not the event loop:** the loop probe stayed ≤0.86s while `progress` hit
  15.7s.
- **Not the API at all:** with ollama called directly and the API idle,
  `progress` still hit 22.4s, Fuseki 8.9s and Postgres 3.7s.
- **Not ollama's CPU:** 19–41% of 800%; the model is `100% GPU`.
- **Two workers are worse:** `progress` max went to 59.7s.
- **It is host memory.** 8 GB unified; the Docker VM holds 4 GB (Fuseki 2.0 GB
  of it), and the model 3.2 GB that cannot be paged. Swap reached 4.75 GB, with
  ~580k swap-outs in one call, and load went 6 → 30.

**Landed:** the production version of the symptom. `_claude_json` called the
**sync** Anthropic SDK inside `async generate_json`, which froze every request
on the worker for the whole call. It now uses `AsyncAnthropic`, one client per
call in `async with`. It is deliberately not cached: `refine.py:113` runs
`asyncio.run` per proposal. It is not `to_thread` either, because that would
hold a thread of the default executor the DB reads share.

**Decided by the owner on 2026-12-20: shrink the Docker VM allotment / Fuseki
heap.** The options it was chosen from, each a trade:

- more host memory;
- a smaller Docker VM allotment or Fuseki heap;
- a smaller model or context;
- ollama `keep_alive: 0`;
- ollama on another host;
- PB-129's stub (since landed, for e2e).

**No budget was raised.**

**Found on the way, filed:**

- **PB-131 (landed).** `gaps/analyze` spent ~5 min producing a reply it threw
  away. `GAP_SCHEMA` had no `maxItems`; it now does.
- **PB-132.** Sync `get_session()` calls inside `async def` handlers.

## 5. Decided, open, and owner-only

**Decided by the owner, 2026-12-20** — each row's status cell carries the
answer; each needs its own design record:

1. **PB-110** — landed 2026-12-28.
2. **PB-108, then PB-109** — the application inventory and the asset-level
   teleology verdict are **in scope** (plan Q4); the README/SPECS claim stands.
   PB-108 landed in three slices, the last on 2027-01-02.
   PB-109's design was approved on 2027-01-02 in seven slices; A landed the same day, B is next.
3. **PB-105** — landed 2026-12-30.
4. **PB-126** — landed 2026-12-28.
5. **PB-129** — landed 2026-12-25.
6. **PB-130** — **shrink the Docker VM allotment / Fuseki heap** (§ 4). Measure
   swap and the `progress` probe before and after.
7. **History log** — the three MAJOR `stop_gate_blocked` entries (2026-12-09,
   -10, -11): the owner asked for **review passes** on the four older records
   they name — PB-075 and PB-118 (over `e2e/lib/demo-recording-flow.ts`,
   `e2e/ask-show-and-tell.spec.ts`, last changed by `d15b743` PB-128), PB-049
   (`lib/types/index.ts`, `c3604b5` PB-133) and PB-050 (`fuseki_client.py`,
   `models.py`, tests, `d4747e0` PB-127). The log is gate-written; do not
   rewrite it by hand.

**Still the owner's:**

- **Licences.** The APQC and TM Forum files in `ReferenceDocs/` are unchecked while
  the repository is public. The same check decides whether a pack may be published
  (PB-140, `docs/OPERATIONS.md` § 3.3).
- **Make the repository private** just before launch.

8. **PB-001** — live Salesforce / Jira credentials in `.env`, an operator action.
9. **PB-121** — CI service credentials need repository secrets the owner must
   create first; `infra/keycloak/ots-realm.json`'s plaintext users need a
   different bootstrap. Both pinned by assertions that fail if they silently
   change.
10. **PB-114** — four of its five invariants are AgentSmith-side, paused by the
    owner on 2026-09-17. **T-D1** in `governance-enforcement-tenant.md` has no
    approval id — the owner runs `agentsmith approve` at a terminal.
11. Plan Q8 (adopt a `CHANGELOG.md` and the gate's changelog rule) — not asked
    on 2026-12-20. (Q9 was answered: repin to v4.1.2, PB-135.)
    (The workflows run AgentSmith 4.1.3 since `dfdf477`.)

**Open, not blocked:**

12. **PB-113** — 14 lint errors, ratcheted not zeroed. Its type errors are 0.
13. **PB-103** — no LLM call emits a span and none routes through a gateway or a
    tenant `models.yaml`. Every record since S14 carries P3 and P10 as gaps
    against it.
14. **`agentsmith-2-0-upgrade.md`** — untracked, `P1` is literal `TODO`. Leave it.
15. **PB-145** — `docs/manual-test-script.md` § 4 names screens that are gone.
    No e2e failure in `chromium` is known or owned by a row.
16. **Two id-for-label nits** (S14 Pass 11): `#function-unit` shows `sales` where
    the option was picked by `Sales`, and the thesaurus trigger shows `apqc` not
    `APQC PCF`. Two e2e assertions match case-insensitively because of it.
17. **Declared and unowned**, all from earlier passes: the alignment
    heatmap's unreachable rows, gated stepper chips with no `aria-disabled`, the presenter's rail toggles reporting PINNED not ON SCREEN,
    `DraftActionCard`'s over-claim, an F7 residue in `initiative_draft.py:181`,
    and a private-name import of `bpmn_utils._BPMN_NS`.

---

## 6. Working tree right now

```
 M .agent-history.log          ← gate-written, pre-existing
 M .claude/launch.json         ← pre-existing
?? .agent-rfc/designs/agentsmith-2-0-upgrade.md   ← leave it, see § 5.10
```

Three entries, all pre-existing. **Stage by explicit path** so none of them
rides along.

---

## 7. How to land a slice

1. **Design first.** One backlog row, one record:
   `agentsmith design new <slug> --scope <path> …`. Answer **every** pillar in
   the form the gate parses — `- P<n> applies|n/a|gap — <why>`. The plan's
   shared `workshop-journey-remediation.md` record covers S1–S15 only; new work
   gets its own, as PB-124, PB-125, PB-127 and PB-128 each did.
2. **Check every path** with `pg._any(path, pg.design_scope(text))` from
   `/Users/mac/.agent-framework/scripts/process_gate.py` — never `fnmatch`. If
   something you need is outside the globs, widen your own record **before**
   editing it and say so in the review, or stop and ask.
3. **Tests that can fail**, then the implementation. Show them red first with
   both readings, mutate **every** assertion you add, and confirm by hash that
   each mutation changed the file before you run it. Add source-side mutations
   too: the regression the test is supposed to catch.
4. **Review** — `## Pass N — findings: K` in the matching record, in the **same
   commit**, until a pass finds 0, then a complete `## Sign-off`. Name the
   `apps/web/node_modules/next/dist/docs/` guide you read (next@16.2.9), per
   `apps/web/AGENTS.md`.
5. **Backlog** — check an id exists before citing it. PB-124 through PB-134 are
   all real. **Then the burndown, in the same commit:** `docs/BURNDOWN.md` —
   paste the check's table if it moved, update today's History row and both
   charts' arrays, and re-run its check until it prints `burndown: MATCH`. A
   plan slice that lands gets ``— ✅ LANDED `sha` (date)`` on its heading in
   the plan; the check counts it there.
6. **Knowledge graph** — `agentsmith gate kg build`, then
   `bash .githooks/process-gate kg check`; commit the fixture if it moved.
7. **One commit**, conventional subject ≤72 characters after the type, with:
   ```
   Design: .agent-rfc/designs/<slug>.md
   Review: .agent-rfc/reviews/<slug>.md
   ```
   A docs-only or records-only commit (`docs/**`, `.agent-rfc/**`, `**.md`) is
   **not** gated and takes no trailers — `5b9be61` is an example, and so is this
   file.

Gated globs: `.agenticframework/process-gates.json`. **Not** gated: `**.md`,
`.agent-rfc/**`, `docs/**`, `data/**`.

---

## 8. Hard product constraints (unchanged)

- **No fabricated counts or scores.** An empty input renders as empty, not as
  zero. PB-057 and PB-074 are the precedents.
- **Denied is not missing.** A 403 and a 404 must not render the same way
  (PB-058).
- **Accepted is not approved** (PB-062).
- **A failure is not a result.** This session's four commits are all one
  variation of it: silence, a guessed control state, a wait with no name.
- **Endpoints come from `apps/web/config/endpoints.json`** — env var, then file,
  then an error naming the key. Never a literal (PB-118).
- **Credentials come from the environment only**, read by variable name
  (PB-119).
