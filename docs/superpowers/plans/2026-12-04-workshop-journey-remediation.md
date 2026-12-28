# Workshop journey remediation — execution plan (2026-12-04)

> **Status lives in [`docs/BURNDOWN.md`](../../BURNDOWN.md).** Each slice heading
> below carries its landing commit; the burndown counts them and its check fails
> if the two disagree. As of 2026-12-28: all 16 slices landed.

Source review: [`docs/UI_REVIEW_2026-12-04.md`](../../UI_REVIEW_2026-12-04.md) (18 findings,
F1–F18). Repo state this plan was written against: **HEAD `99cc2d7`**, branch `main`.
**`main` is now `f3ea3fa`** — the evidence-store branch landed on 2026-12-05
(next block). Every anchor below was re-verified against `f3ea3fa`; the only ones
that moved are F16's three rail line numbers, corrected in S13.

**Audience.** The executor is a model working slice by slice with no access to the
conversation that produced this plan. Every slice states exact paths, exact
symbol names as they exist at `99cc2d7`, the exact commands, the expected output,
and a "done when". Where an ambiguity could not be resolved it is in
[`## Open questions`](#open-questions) with the slice it affects named.

**Do not** treat the review as ground truth. Each slice below cites evidence this
plan re-verified by opening the file. Two review claims were found **wrong** and
are corrected in place — see Slice 6 and [`## Corrections to the review`](#corrections-to-the-review).

**Branch `claude/beautiful-kapitsa-d578d8` LANDED on `main` on 2026-12-05, before
this plan runs.** Its 8 commits (forked at `f31e451`) close PB-063, PB-064,
PB-076, PB-084, PB-083 and PB-096, adding ~16 `services/api/evidence_*.py`,
three Alembic migrations, and changes to `connectors_router.py`,
`engagements_router.py`, `db_models.py`, `workshop-workspace.tsx` and
`lib/types/index.ts`.

**How it landed, because it matters for your own commits.** A merge commit was
refused by the gate: one commit carries one `Design:` trailer
(`scripts/process_gate.py:417` — `trailer()` returns a single value), and no one
design covers all 40 files, so the gate reported "scope does not cover" for every
path. The hooks have no merge concept at all (`grep -in merge .githooks/commit-msg
.githooks/pre-commit .githooks/pre-push .githooks/process-gate` → 0 hits). The
eight commits were therefore replayed with `git cherry-pick f31e451..<branch>`,
each keeping its own design and review trailers, and each passed the gate
individually. `main` is now `f3ea3fa`; `git diff --name-only <branch> main`
returns `README.md` alone. **Take the lesson for S1–S16: land each slice as its
own commit with its own trailers. Do not batch slices behind one merge — the gate
will refuse it, and only the owner can approve a deviation.**

State after the landing, verified:

- **S13 step 1 is DONE.** `b667baa` (the replayed `ffafc04`) fixed PB-063 in
  `workshop-workspace.tsx:192` via `lib/workshop/key-intent.ts` with 164 lines of
  unit test, and archived PB-063. The step is struck in S13. S13's F16 and F17
  still stand; **F16's line numbers shifted down by 3** and are corrected there.
- **S2 is now the right next move, and still red.** `bash .githooks/process-gate
  kg check` fails on `f3ea3fa` and regenerates the graph in place (dirtying the
  tree). The landing added ~20 `services/api/` files, so the graph is staler than
  when this plan was written. Run S2 first; nothing else needs doing to unblock it.
- **No PB id collision.** Highest id on `main` at `f3ea3fa` is PB-107
  (`grep -oE "PB-[0-9]{3}"` over `docs/PRODUCT_BACKLOG.md` and
  `docs/PRODUCT_ARCHIVE.md`), so PB-108…PB-115 below are free. Re-check before
  minting.
- **Anchors re-verified on `f3ea3fa`:** `process_model_router.py:573,605,627,793`
  (S11, S15), `ontology_router.py:84,240,290,357` (S16),
  `reality-workspace.tsx:235` and `:264` (S6, S8),
  `process-model-workspace.tsx:827` (S13/F17) — all unchanged. Only F16 moved.
- **Tests on `f3ea3fa`:** `cd apps/web && npm test` → 168/168 pass (was 150).
  With Postgres and Fuseki up from `docker-compose.yml`, the API suite → **397
  passed, 0 failed**. So the suite is green before you start; any red you see
  later is yours. 377 SAWarnings name 28 duplicate-registered row classes, 17 of
  them pre-merge — a pre-existing double-import in the harness, unfiled, not in
  scope for any slice below.


---

## 0 · Read this before touching anything

### 0.1 What is gated, and what that costs you

`.agenticframework/process-gates.json` (verified at `99cc2d7`):

| Gated — needs a design record, a review record, and `Design:`/`Review:` commit trailers | Not gated |
|---|---|
| `apps/**`, `services/**`, `runtime/**`, `scripts/**`, `infra/**`, `fixtures/**`, `.github/**`, `.githooks/**`, `.agenticframework/**`, `main.py`, `pyproject.toml`, `uv.lock`, `docker-compose.yml`, `.python-version`, `.env.example`, `.claude/settings.json` | `**.md`, `.agent-rfc/**`, `docs/**`, `ReferenceDocs/**`, `data/**`, `**/node_modules/**` |

Consequences you must plan around:

- **Every behavioural slice in this plan lands in `apps/**` or `services/**`.** All of
  them are gated. That is why Slice 1 is a design record and not code.
- `docs/**` and `**.md` are not gated, so **this plan itself needs no design record**,
  and neither does Slice 3 (docs) or the `.agent-rfc/**` half of Slice 14.
- `.claude/launch.json` is **not** gated (only `.claude/settings.json` is). It is
  modified in the working tree at `99cc2d7` and holds this machine's absolute
  path — **leave it uncommitted**.

### 0.2 The records contract, exactly

Verified by reading `~/.agent-framework/scripts/process_gate.py` (installed
framework **4.0.1**, confirmed with `agentsmith version`) and
`.githooks/{chain,commit-msg,pre-commit,pre-push,process-gate}`.

**Design record** — `.agent-rfc/designs/<slug>.md`, written by
`agentsmith design new <slug> --scope <glob>` (repeat `--scope` per glob):

- YAML front matter with `status: active` (or `done`) and a non-empty `scope:` list.
  `check_design` returns `has no front matter` / `scope lists no paths` otherwise.
- Sections `## Problem`, `## Approach`, `## Pillars`, `## Deviations`,
  `## Dependencies`, `## Levers`.
- `## Levers` must cite **at least one** backticked slug that exists in
  `docs/review-levers.md`, or the gate says
  `'## Levers' cites no lever from … — work its checklist and name what applied`.
- `## Pillars`: one line per pillar, each `applies — how` / `n/a — why` /
  `gap — <backlog id>` / `**deviation D<n>**`. **A `TODO` is a refusal** —
  `.agent-rfc/designs/agentsmith-2-0-upgrade.md:20-29` is the worked example of a
  design the gate cannot use.
- `## Deviations`: `none`, or each with an approval id (see 0.4).

**Review record** — `.agent-rfc/reviews/<slug>.md`:

- Headings exactly `## Pass N — findings: K`. The regex is anchored
  (`process_gate.py:373`): **nothing may follow the count**, numbering must run
  `1..N` with no holes, and the **last pass must report `0`**.
- Then a complete `## Sign-off` block: one line per Group 1–7, each marking
  **exactly one** of `[x] checked` / `[x] n/a` / `[x] gap`, and anything that is
  not `checked` must say why on the same line.
- **The review file must be changed in the same commit as the code**, or the gate
  says `… is not changed in this commit — a review older than the change cannot
  vouch for it`.

The shape that the live gate **accepted** at `f31e451` is
`.agent-rfc/reviews/pb-058-denied-vs-missing.md`. **Copy that file's shape.** It is
the only shape confirmed to pass in this repo at this framework version.

**Commit trailers** — every commit touching a gated path:

```
Design: .agent-rfc/designs/workshop-journey-remediation.md
Review: .agent-rfc/reviews/workshop-journey-remediation.md
```

Both must name a file **directly** under those directories (no `#` section refs —
this repo keeps a record per change). Subject must be a Conventional Commit
≤72 chars after the type.

**`KG query:` is NOT required.** `.agenticframework/process-gates.json` has no
`knowledge_graph` key, so `process_gate.py:200` resolves `kg_mode` to `"off"` and
`kg_problems` never runs. Verified against
`.agent-rfc/reviews/pb-058-denied-vs-missing.md`, which carries no `KG query:` line
and was accepted at `f31e451`. Do not add one; do not let an older briefing talk
you into it.

### 0.3 `agentsmith gate kg impact` — not broken, and not useful yet

```
$ agentsmith gate kg impact --staged
{"files": [], "groups": [], "unknown": [], "query": "kg:e3b0c44298fc"}
```

`kg:e3b0c44298fc` is the SHA-256 prefix of the empty input. The set is empty
because **nothing gated is staged or modified** at `99cc2d7` — the only tracked
modification is `.claude/launch.json`, which is ungated. This is correct
behaviour, **not a defect**, and the review's §1 table is right about the output
while leaving the benign cause unstated.

The graph itself is real and does cover the frontend —
`.agent-rfc/fixtures/knowledge_graph.json` holds 679 nodes, of which 406 are
`apps/web/**` and 108 are `.tsx`. So **once you `git add` a gated file,
`agentsmith gate kg impact --staged` returns a useful impact set.** Run it after
staging, in every gated slice, and read what it lists.

### 0.4 Deviations need the owner, and you cannot get one

```
$ agentsmith approve --help
PreToolUse:Bash hook error: `agentsmith approve` records the owner's permission
and asks for it at a terminal — an agent's shell has none, so this cannot
complete here. Ask the owner to run it.
```

Verified at `99cc2d7`. **If a slice needs a deviation: STOP, do not commit
anything in that design's scope, and ask the owner to run `agentsmith approve
<design-path> D<n>` at a terminal.** Name the deviation and what it gives up.
No slice in this plan is expected to need one; if one does, that is the signal
that the slice was mis-scoped.

### 0.5 Repo gate commands and their output at `99cc2d7`

`docs/review-levers.md` § Repo gates is authoritative. Measured baselines:

| Command | Output at `99cc2d7` |
|---|---|
| `cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS/apps/web && npm test` | `# tests 150` / `# pass 150` / `# fail 0` |
| `cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS && uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests` | **Postgres up:** all pass. **Postgres down:** `182 passed, 8 failed, 50 errors`, every failure and error `psycopg.OperationalError … port 5434 … Connection refused` |
| `cd apps/web && npx tsc --noEmit` | **45** `error TS` lines across **21** files. **Red at HEAD.** |
| `cd apps/web && npm run lint` | `✖ 9256 problems (543 errors, 8713 warnings)`. **Red at HEAD.** |
| `ruff check .` and `ruff format --check .` (pin `ruff==0.15.20`, per `.github/workflows/ci-python-fastapi.yml`) | clean |
| `bash .githooks/process-gate kg check` | `❌ knowledge_graph.json was stale — it has just been regenerated in place; COMMIT .agent-rfc/fixtures/knowledge_graph.json`. **Red at HEAD, and it dirties the working tree.** |

A **bare** `pytest` or `uv run pytest` at the repo root collection-fails for want
of `psycopg`. Never run it; never report its failure as a regression.

### 0.6 Bringing the stack up

`docker-compose.yml` at `99cc2d7` (verified): `postgres` publishes **5434→5432**
(`postgres:17-alpine`, user/pass/db all `ots`), `fuseki` publishes **3030**
(`stain/jena-fuseki:5.1.0`, admin password `admin`), `keycloak` publishes **8081**.
`apps/web/playwright.config.ts:11` names the prerequisite in its own docstring.

```
cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS
docker compose up -d postgres fuseki          # API suite + chromium e2e
docker compose up -d keycloak                 # additionally for sso-required
```

**If Docker cannot run** (no daemon, no permission, image pull blocked): do **not**
report the 8 failures + 50 errors as regressions and do **not** claim a slice
verified. Write in the slice's review pass, verbatim:
`API suite: 182 passed; 58 blocked on Postgres :5434 (Connection refused), not
run against a live DB.` Then say the same in your hand-off. A slice whose only
evidence is a blocked suite is **not** done — hold it and say so.

### 0.7 Next.js

`apps/web/AGENTS.md` (loaded via `apps/web/CLAUDE.md`) requires reading the
relevant guide under `apps/web/node_modules/next/dist/docs/` **before writing any
frontend code**. That directory exists at `99cc2d7` (`01-app`, `02-pages`,
`03-architecture`, `04-community`, `index.md`). `next` is pinned to `16.2.9`,
React to `19.2.4`. Your training data is older than both. Read the guide.

### 0.8 The `scripts/` question — resolved, once, here

`CLAUDE.md` says `scripts/` is vendored from AgentSmith and must be edited
upstream. **That line is stale.** Verified at `99cc2d7`:

```
$ git ls-files scripts/ | wc -l        →  0
$ git ls-files runtime/ | wc -l        →  0
$ ls scripts/                          →  .ruff_cache  __pycache__  security
```

Framework 3.0.0 de-vendored both; nothing under either path is tracked. So the
upstream-edit rule has nothing to apply to, and dropping a new file into
`scripts/` would make it the **first tracked file** in a directory the framework
deliberately emptied — a silent re-vendoring, in a gated path, that the next
`agentsmith upgrade` would collide with.

**Decision for this plan — one rule, no exceptions:**

1. **Nothing new goes in `scripts/`.** Not a gate script, not a helper.
2. **Nothing new gets a new top-level directory.** A new top-level path is
   absent from the `gated` list, so code placed there would be **ungated** —
   that is `gate-integrity` run backwards, and it is worse than the problem.
3. **Repo-owned checks go where the repo's gates already run them:**
   - Python → `services/api/tests/test_*.py` (gated, and run by both repo gates
     and `ci-python-fastapi.yml`).
   - TypeScript → `apps/web/lib/**/*.test.ts` (gated, and globbed by
     `npm test`, which is literally `tsx --test lib/**/*.test.ts lib/*.test.ts`).
   - CI steps → `.github/workflows/*.yml` (gated, repo-owned, **not** vendored).
4. **Anything that must change the gate itself** — `process_gate.py`,
   `gate_steps.py`, `verify_system.py`, `mutation_check.py`, or
   `.githooks/pre-push` (whose header says "Copied verbatim into every repo that
   adopts the process gates") — **is AgentSmith work, not OTS work.** Editing it
   here forks the gate, and CI would not run the fork anyway: CI installs the
   pinned provider release `bobbyaqlaar/AgentSmith/.github/actions/setup-agentsmith@v3.0.0`.

**If this choice turns out wrong** — e.g. the owner wants a repo-local gate
directory — the executor does **not** improvise. It: (a) stops, (b) asks the owner
for the path, (c) treats adding it to `.agenticframework/process-gates.json`
`gated` as its own gated change needing its own design record, because that file
is itself gated and widening the gate map is exactly the kind of edit
`gate-integrity` exists to slow down. Record it as a deviation if the owner wants
it done out of order.

### 0.9 Owner prerequisites

Not the executor's to fix. Verified at `99cc2d7`:

| # | Item | Blocks |
|---|---|---|
| O1 | `.agent-rfc/designs/governance-enforcement-tenant.md:22` — deviation **T-D1** reads "approved by the owner in chat and will be re-recorded with `agentsmith approve` after G1". There is still **no approval id**. | Nothing in this plan. No slice here commits inside that design's scope (`templates/**`, `services/api/tests/test_template_models.py`). |
| O2 | `.agent-rfc/designs/agentsmith-2-0-upgrade.md:20-29` — P1 through P12 are literal `TODO`, so the gate cannot use it. The file is **untracked**. | Nothing in this plan. **Do not commit it** and do not try to fill in its pillars. |
| O3 | `governance-enforcement-tenant.md:20` — "**Owner decision 2026-09-17: no further AgentSmith work.** G2–G7 are paused." | **Four of the five invariants** in [`## 2`](#2--the-five-invariants). They are framework work and cannot be built from this repo while G2–G7 are paused. |
| O4 | Review § 7 Q1, Q2, Q3, Q5, Q6 — see [`## Open questions`](#open-questions). | Named per slice there. |

`docs/TODO-implementation-plan.md` is **frozen legacy**. History only. Never cite
it as current intent.

---

## 1 · Slice sequence

16 slices. Naming matches `docs/superpowers/plans/YYYY-MM-DD-slug.md`, the
existing convention — this plan starts no new one, and `docs/superpowers/{specs,plans}/`
stays planning history until the two fold into one document.

Dependency summary:

```
S1 (design)  ──┬── blocks every gated slice: S4..S16
S2 (KG)      ──┴── blocks CI green for every slice
S3 (docs)    ─── blocks nothing; do it early, it is the gate list you will cite
S4 (CI load) ─── blocks CI verification of S5..S16
S5 (web CI)  ─── blocks the "unbypassable" claim of S6..S16
S6..S13      ─── independent of each other
S14 (e2e)    ─── needs S6 (the links it will click must exist)
S15, S16     ─── independent; S16 needs its OWN design record
```

---

### S1 · Write the design record — ✅ LANDED `1ef143d` (2026-12-05)

`.agent-rfc/designs/workshop-journey-remediation.md` (451 lines): front matter
`status: active` with the 16 globs, all six sections, **all 14 pillars answered,
no `TODO`**, no deviations, no dependencies, 24 lever slugs each verified present
in `docs/review-levers.md`. P13 and P16 rewritten from `gap` to `applies` as
step 4 directs, with `gap — PB-114` and `gap — PB-110` for the declared residue.
`.agent-rfc/reviews/workshop-journey-remediation.md` opened with no passes, the
measured baseline, and the Step 2.4 obligation. Committed with no trailers and no
gate complaint. **S4–S15 are unblocked.**

Two departures from the letter of this slice, both deliberate: F9 was added to
`## Problem` (step 2's list omits it, but S15 fixes it and is inside S4–S15), and
P7 does **not** claim the `next@16.2.9` guides were read — S1 writes no code, so
the design records reading them as a per-slice obligation instead.

**Follow-up fix, same slice.** The 14 pillar answers were first written with a
bold id and the verdict in backticks:

```
- **P1 Requirements and Design** — `applies` — the journey has six approved designs …
```

The gate could not read one of them: `gate_models.py:911` parses `^-\s*(?P<ids>P\d+)\s+(?P<verdict>…)`, so a
bold id and a backticked verdict make the answer invisible — and
`_MEANT_AS_ANSWER` (`:916`) cannot flag it either, because that pattern also
requires a bare `- P<n>`. All 14 read as unanswered; the session-start hook
reported it as "'## Pillars' does not answer P1". The skeleton
`agentsmith design new` writes is already the right shape
(`agentsmith/machine/governance.py:204` → `- P{id} TODO — …`); the bolding was
added when the answers were filled in. Rewritten to `- P<n> applies|n/a|gap — …`
and verified by running the gate's own `check_design` over the file: 0 errors,
and `pillar_kinds` returns all 14. **Lesson for every slice below: the pillar
answer form is `- P<n> <verdict> — <why>`, nothing before the `P`.**

**Fixes:** nothing yet. It is the gate's precondition for S4–S15.
**Levers:** `design-before-code`, `small-verified-slices`, `guards-must-be-able-to-fail`.
**Gated?** No — `.agent-rfc/**`. Commit this slice **with no trailers**.

**Files touched (exactly one):**
`.agent-rfc/designs/workshop-journey-remediation.md`

**Steps**

1. From the repo root:

   ```
   agentsmith design new workshop-journey-remediation \
     --scope 'apps/web/components/shell/**' \
     --scope 'apps/web/components/alignment/**' \
     --scope 'apps/web/components/reality/**' \
     --scope 'apps/web/components/initiatives/**' \
     --scope 'apps/web/components/process/**' \
     --scope 'apps/web/components/process-model/**' \
     --scope 'apps/web/components/workshop/**' \
     --scope 'apps/web/components/teleology/**' \
     --scope 'apps/web/components/bpmn/**' \
     --scope 'apps/web/app/engagements/**' \
     --scope 'apps/web/lib/**' \
     --scope 'apps/web/e2e/**' \
     --scope 'services/api/process_router.py' \
     --scope 'services/api/process_model_router.py' \
     --scope 'services/api/tests/**' \
     --scope '.github/workflows/**'
   ```

   It writes the skeleton with `status: active` and those globs. **Do not
   hand-roll the front matter.**

2. `## Problem` — one paragraph per finding this design covers (F1, F2
   containment, F6 part, F7, F8, F10, F11, F12, F13, F14, F15, F16, F17), each
   naming the `file:line` evidence from the slice below. State plainly that the
   source is `docs/UI_REVIEW_2026-12-04.md` and that this plan re-verified each
   citation.

3. `## Approach` — the slice list from this document, S4 through S15, in order,
   one short paragraph each.

4. `## Pillars` — **all 14.** `docs/UI_REVIEW_2026-12-04.md` **§ 4 · Pillar sweep**
   (lines 666–772) was written to be lifted and says so at line 668: *"Written to
   be lifted verbatim into a `## Pillars` section."* **Lift it**, then make these
   edits, because § 4 was written about the review document and this design is
   about code:

   | Pillar | § 4 says | Write instead |
   |---|---|---|
   | P1 | `applies` | `applies` — keep, and add that this design is the record for S4–S15 and that F3/F4/F5/F6-full/§5.2 are explicitly out of its scope and need their own designs. |
   | P2 | `applies`, "adds no files but one markdown document" | `applies` — rewrite: the changes reuse the confirm `Dialog` already in `enterprise-functions-directory.tsx:205-242`, `StatusBanner`, `WizardFooter`, `buttonVariants`; **0 new packages**. Say that `agentsmith gate kg impact --staged` was empty **because nothing gated was staged**, and that it is re-run per slice after `git add`. |
   | P3 | `gap — PB-103` | keep verbatim. |
   | P4 | `applies` | `applies` — rewrite: name the tests each slice adds (they are listed per slice below) and the three Group 5 levers that stay mechanically unverifiable (`keyboard-and-screen-reader-operable`, `works-at-real-viewport-sizes`, `matches-the-existing-component-language`), per `~/.agent-framework/docs/validation-checklist.md` Step 2.4. |
   | P7 | `applies` | keep; add that `next@16.2.9` guides under `apps/web/node_modules/next/dist/docs/` were read (0.7). |
   | P8 | `n/a` | `n/a — this design wires no new endpoint; the OTLP endpoint stays http://localhost:6006/v1/traces per CLAUDE.md, and instrumenting the routers is PB-103.` |
   | P9 | `n/a` | keep verbatim. |
   | P10 | `gap — PB-103` | keep verbatim. |
   | P11 | `applies` | keep; keep the `ET.fromstring` entity-hardening observation as an out-of-scope note. |
   | P12 | `n/a` | keep verbatim. |
   | P13 | `gap — F11, F12` | **rewrite as `applies`** — S4 and S5 close the frontend-CI half of that gap and S14 closes the e2e half; declare the residue as `gap — PB-114` (0.8 rule 4: the framework-side invariants cannot be built here). |
   | P14 | `applies` | keep; keep the `data/baselines/**` vs `element_meta` note for whoever does PB-111. |
   | P15 | `applies` | keep verbatim. |
   | P16 | `gap — F6, F8` | **rewrite**: S9 and S10 give F8's control a confirmation and F6's dismissal an undo, so this becomes `applies`, with `gap — PB-110` for the full authoring/undo surface. |

5. `## Deviations` — `none`. If you find you need one, see 0.4: **stop**.

6. `## Dependencies` — `none` (direct or transitive). **No slice in S4–S15 adds a
   package.** If one appears to, that slice is mis-scoped — stop and say so.

7. `## Levers` — cite, with one line each saying what it caught:
   `intuitive-journey`, `implemented-not-invoked`, `single-source-of-truth`,
   `one-catalog`, `irreversible-needs-confirmation`, `no-double-submit`,
   `ambiguous-signals`, `aggregates-name-their-scope`, `one-verdict`,
   `failure-is-not-a-result`, `keyboard-and-screen-reader-operable`,
   `works-at-real-viewport-sizes`, `matches-the-existing-component-language`,
   `gate-integrity`, `run-the-gates-ci-lists`, `docs-match-behaviour`,
   `grep-for-siblings`, `no-redundant-artifacts`, `test-the-contract`,
   `out-of-order-and-repeated`, `declared-vs-enforced`, `backlog-discipline`.
   Every one of those slugs is in `docs/review-levers.md` at `99cc2d7` — do not
   invent a slug.

8. Also create `.agent-rfc/reviews/workshop-journey-remediation.md` now, with the
   header shape of `.agent-rfc/reviews/pb-058-denied-vs-missing.md` and **no
   passes yet**. S4 adds `## Pass 1 — findings: 0`; each later slice adds the
   next pass and rewrites the `## Sign-off` block to cover the cumulative state.
   One record, one pass per slice commit — the same way
   `.agent-rfc/reviews/wizard-step6-initiatives.md` carries four.

**Commit**

```
docs: design the workshop journey remediation
```

(no trailers — `.agent-rfc/**` is ungated)

**Done when**

- `.agent-rfc/designs/workshop-journey-remediation.md` has front matter with
  `status: active` and the 16 scope globs.
- All six required sections are present, **no pillar line contains `TODO`**, and
  every one of the 14 pillars reads `applies` / `n/a` / `gap — PB-###`.
- `## Levers` cites ≥1 slug present in `docs/review-levers.md`.
- `.agent-rfc/reviews/workshop-journey-remediation.md` exists.
- The commit lands with no gate complaint.

---

### S2 · Commit the rebuilt knowledge graph — ✅ LANDED `e313128` (2026-12-05)

Rebuilt 679 → 580 nodes (0 under `scripts/**` and `runtime/**`, 23
`services/api/evidence_*` files picked up); `kg check` ✅ on a clean tree over
412 tracked files, 166 guardrails, 101 edges, and a re-run leaves the tree
clean. PB-115 archived. The steps below are kept as the record of what ran.

**Fixes:** `bash .githooks/process-gate kg check` is **red at HEAD**, which fails
the `"Knowledge Graph is current (Pillar 2)"` step of
`.github/workflows/ci-python-fastapi.yml`. Nothing else can be verified in CI
until this lands. New row **PB-115**.
**Levers:** `gate-integrity`, `environment-parity`.
**Gated?** No — `.agent-rfc/**`.

**Files touched:** `.agent-rfc/fixtures/knowledge_graph.json`

**Ordering — resolved.** Branch `claude/beautiful-kapitsa-d578d8` landed on
2026-12-05 (`f3ea3fa`), so the hazard this slice carried is gone: rebuild now and
the graph covers the ~20 new `services/api/` files. `kg check` was confirmed red
on `f3ea3fa` after the landing. Do S2 first, before any other slice.

**Evidence (re-verified)**

```
$ bash .githooks/process-gate kg check
❌ knowledge_graph.json was stale — it has just been regenerated in place;
   COMMIT .agent-rfc/fixtures/knowledge_graph.json (re-running now passes without the commit)
$ git diff --stat .agent-rfc/fixtures/knowledge_graph.json
 1 file changed, 3799 insertions(+), 5324 deletions(-)
```

The committed graph holds 44 `scripts/**` and 41 `runtime/**` nodes while
`git ls-files scripts/ runtime/` returns `0` for both — the graph still maps the
tree as it was before framework 3.0.0 de-vendored them. **Note the trap:**
`kg check` regenerates the file **in place** as a side effect, so a bare
diagnostic run leaves the working tree dirty.

**Steps**

1. `cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS`
2. `agentsmith gate kg build`
3. `git add .agent-rfc/fixtures/knowledge_graph.json`
4. `bash .githooks/process-gate kg check` → expect no `❌` line.
5. `git status --porcelain` → expect exactly
   `M  .agent-rfc/fixtures/knowledge_graph.json` staged, plus the pre-existing
   ` M .claude/launch.json` and the untracked files. **Nothing else.**

**Commit**

```
chore: rebuild the committed knowledge graph
```

**Done when** `bash .githooks/process-gate kg check` prints no `❌` on a clean
tree, and re-running it leaves `git status --porcelain` unchanged.

**Carry-forward for every later slice:** after staging a gated change, run
`agentsmith gate kg build` and include `.agent-rfc/fixtures/knowledge_graph.json`
in the **same** commit.

---

### S3 · Tell the levers doc the truth about the gates — ✅ LANDED `dbc7002` (2026-12-05)

`docs/review-levers.md` § Repo gates: the **API** row names
`docker compose up -d postgres fuseki`, ports 5434/3030 and the 58-blocked cold
reading against **397 passed** with both up; the **E2E** row names all three
service dependencies and that `sso-required` fails closed; the **CI** row now
lists the **eight** workflows that exist, says `eval-ttft-live.yml` does not, and
states that this `main` has never had a CI run; a new **Typecheck/Lint** row
records the measured baseline. `docs/PRODUCT_BACKLOG.md` gained **PB-108–PB-114**
(PB-111 in P0, PB-108–PB-110 in P1, PB-112–PB-114 in P2); PB-115 was already
archived by S2, which is the eighth of the eight ids this slice was to produce.

Two departures from the letter of this slice. The baseline is cited at **`cc6f513`**,
not `99cc2d7` — it was re-measured at HEAD (45 `tsc` errors / 21 files; 9256 lint
problems: 543 errors, 8713 warnings, 1 error and 207 warnings `--fix`-able) and is
unchanged, since only `docs/**` and `.agent-rfc/**` have moved since. And the
**E2E** row additionally records that `ots-keycloak-1` is stopped on this machine,
so `sso-required` cannot be run here at all — a fact the slice did not ask for but
which decides whether its own instruction can be followed.


**Fixes:** F18, and the CI row's two silent omissions.
**Levers:** `docs-match-behaviour`, `ambiguous-signals`, `aggregates-name-their-scope`.
**Gated?** No — `docs/**`.

**Files touched:** `docs/review-levers.md` (only inside `## Repo gates`, lines
110–124 — the header at 112–114 says that section is the **only** locally-owned
part and that lever wording above it must never be edited), and
`docs/PRODUCT_BACKLOG.md`.

**Steps**

1. In `docs/review-levers.md`, the **API** row (line 119), append:

   > requires `docker compose up -d postgres fuseki` (Postgres on **5434**,
   > Fuseki on **3030**). 58 of these tests are DB-backed and **fail, not skip**,
   > without them: a cold machine sees `182 passed, 8 failed, 50 errors`, every
   > one `psycopg.OperationalError … Connection refused`. That is "service
   > down", not "code broken".

2. The **E2E** row (line 120), append:
   `chromium` needs Postgres 5434 + Fuseki 3030; `sso-required` additionally
   needs Keycloak on 8081 and **fails closed** if it is absent
   (`apps/web/playwright.config.ts:11-13`).

3. The **CI** row (line 121): it lists `eval-ttft-live.yml` as present. It is
   **not** — `ls .github/workflows/eval-ttft-live.yml` → `No such file or
   directory`. Correct the list to the eight files that exist
   (`agentsmith-gates.yml`, `cd-production.yml`, `cd-staging.yml`,
   `ci-python-fastapi.yml`, `eval-fairness.yml`, `eval-hallucination.yml`,
   `eval-scorecard.yml`, `eval-security.yml`) and add: `ci-python-fastapi.yml`
   calls `./.github/workflows/eval-ttft-live.yml`, which does not exist — see S4.

4. Add a **Typecheck/Lint** row recording the measured baseline at `99cc2d7`:
   `cd apps/web && npx tsc --noEmit` → **45 errors / 21 files**;
   `cd apps/web && npm run lint` → **543 errors, 8713 warnings**. Both red at
   HEAD; neither has a CI job until S5. Reference **PB-113**.

5. Add to `docs/PRODUCT_BACKLOG.md` (keep the existing table shape, `Status`
   `Open`, `Notes` carrying the date and the evidence). Highest existing id at
   `99cc2d7` is **PB-107**, so these are new, not duplicates:

   | ID | Item | Band |
   |---|---|---|
   | PB-108 | Engagement-scoped application & platform inventory (name, owner, bought/built, age) + `replaces` on `Initiative` — F4 | P1 |
   | PB-109 | Asset-level teleology verdict (`serves / partly / does not serve` + why), read by the step-5 ranking — F5 | P1 |
   | PB-110 | Manual initiative authoring and editing: `POST`/`PATCH` `InitiativeRow`, "New initiative", inline edit — F6 (full) | P1 |
   | PB-111 | Carry `element_meta`, OWL `linkedBpmnElements` and element comments across a BPMN regeneration by old→new id map — F2 (full) | P0 |
   | PB-112 | Decision-rights capture on the actor/role record, surfaced in step 1 and on the presenter step slide — review §5.2 | P2 |
   | PB-113 | Frontend type and lint baselines: 45 `tsc --noEmit` errors, 543 eslint errors at `99cc2d7`; ratcheted but not zeroed by S5 | P2 |
   | PB-114 | Gate invariants that are AgentSmith-side and unbuildable from this repo while G2–G7 are paused: tagless one-commit verification tree, CHANGELOG-bullet-cites-a-test, the generated-GitHub-expression sweep | P2 |
   | PB-115 | Committed knowledge graph was stale at `99cc2d7` (3799+/5324−); `kg check` red in CI. Closed by S2 — archive it with that evidence | P0 |

   Reuse, **do not duplicate**, the ids the review names as still open: **PB-052**
   (stream context), **PB-061** (confirmation on Dismiss — closed in part by S10),
   **PB-063** (presenter key handler — **closed on `main` by `b667baa` and
   already archived; do not re-archive it, and do not credit it to S13**), **PB-088** (presenter
   content), **PB-090**, **PB-091**, **PB-093** (projector theme — adjacent to but
   distinct from S13's reachability fix), **PB-103** (OTel + LLM gateway),
   **PB-105** (step 7 handoff).

**Commit**

```
docs: record the Postgres dependency and the CI gaps
```

**Done when** the API row names `docker compose up -d postgres fuseki`, port
5434 and the 58-blocked reading; the CI row no longer claims a workflow that is
absent; the eight new PB rows exist with no id below PB-108.

---

### S4 · Make `ci-python-fastapi.yml` loadable again — ✅ LANDED `88868ae` (2026-12-05)

**Fixes:** a verified blocker the review did not report.
`.github/workflows/ci-python-fastapi.yml` ends with
`eval-ttft-live: uses: ./.github/workflows/eval-ttft-live.yml`, and that file does
not exist. GitHub rejects a workflow whose called reusable workflow is missing,
so **the entire API CI workflow — ruff, `kg check`, the RFC gate, the API suite —
never runs**. This is consistent with the backlog's own note (line 44): *"GitHub
has not run this `main`."*
**Levers:** `gate-integrity`, `guards-must-be-able-to-fail`, `implemented-not-invoked`.
**Gated?** **Yes** (`.github/**`). Needs S1.

**Files touched:** `.github/workflows/ci-python-fastapi.yml`

**Evidence**

```
$ ls .github/workflows/eval-ttft-live.yml
ls: .github/workflows/eval-ttft-live.yml: No such file or directory
$ ls .github/workflows/
agentsmith-gates.yml  cd-production.yml  cd-staging.yml  ci-python-fastapi.yml
eval-fairness.yml     eval-hallucination.yml  eval-scorecard.yml  eval-security.yml
```

**Steps**

1. **Remove the `eval-ttft-live` job** from `ci-python-fastapi.yml`. Do **not**
   author a new `eval-ttft-live.yml`: the other eval workflows are
   `agentsmith sync` territory and TTFT is opt-in, so inventing one here would
   drift from the framework's templates. Removing a reference to a file that does
   not exist cannot lose coverage that was never running.
2. In its place leave a comment naming what was removed, why, and the restore
   path: `agentsmith sync` re-renders the eval workflows from the framework's
   `workflow-templates/`; if TTFT is wanted, it comes from there, not from a
   hand-written copy.
3. Update the trailing `NOTE:` comment block (the one that says the frontend gate
   has no CI job) to point at the job S5 adds.

**Tests**

```
cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS
python3 -c "import yaml,sys; d=yaml.safe_load(open('.github/workflows/ci-python-fastapi.yml')); \
print(sorted(d['jobs'])); \
sys.exit(1 if 'eval-ttft-live' in d['jobs'] else 0)"
```

Expected: the printed job list contains `guardrails`, `eval-scorecard`,
`eval-fairness`, `eval-hallucination`, `security-checks` and **not**
`eval-ttft-live`; exit 0.

Then assert it mechanically, so it cannot regress — add to
`services/api/tests/test_ci_workflow_refs.py` (new file, gated, picked up by the
API gate and by `ci-python-fastapi.yml` itself):

- `test_every_called_workflow_exists` — walk `.github/workflows/*.yml`, collect
  every `uses:` value beginning `./`, and assert the path exists on disk.
  This is a `check-that-fires-on-everything` test: assert the collected set is
  **non-empty** before asserting each member, or an empty walk passes vacuously.

**Commit**

```
ci: drop a job that calls a workflow this repo does not have

Design: .agent-rfc/designs/workshop-journey-remediation.md
Review: .agent-rfc/reviews/workshop-journey-remediation.md
```

Add `## Pass 1 — findings: 0` plus the full `## Sign-off` block to the review
record in the **same** commit.

**Done when** the yaml check above exits 0;
`uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests/test_ci_workflow_refs.py`
reports 1 passed; the commit carries both trailers and the rebuilt KG fixture.

**Blocks:** CI verification of S5–S16.

---

### S5 · A frontend CI job that fails rather than skips — ✅ LANDED `126db54` (2026-12-05)

**Fixes:** review §5.8 and the `P13 Gate Integrity` gap. `docs/review-levers.md`
§ Repo gates line 121: *"Unit row above has no CI job yet — no Node/npm setup
in-repo."* Re-verified: no workflow mentions `node`, `npm` or `setup-node`.
This is the slice without which every later UI slice's "unbypassable" claim is
false.
**Levers:** `gate-integrity`, `run-the-gates-ci-lists`, `environment-parity`,
`guards-must-be-able-to-fail`, `ambiguous-signals`.
**Gated?** **Yes** (`.github/**`, `apps/**`). Needs S1, S4.

**Files touched**

- `.github/workflows/ci-web.yml` (new)
- `apps/web/ci-baseline.json` (new)
- `docs/review-levers.md` § Repo gates (ungated; same commit is fine)

**The problem this slice has to solve honestly.** `npm test` is green (150/150).
`tsc --noEmit` and `npm run lint` are **red at HEAD** — 45 type errors across 21
files, 543 lint errors. Making either blocking today would make the new job red
on arrival; dropping them would be the "skip" this invariant forbids. So:

**Design: a ratchet.** `apps/web/ci-baseline.json` holds the committed counts.
The job recomputes them and **fails if either goes up**. It fails, it does not
skip; it cannot be satisfied by not running; and it does not require fixing 588
pre-existing problems first. The residue is declared as **PB-113**, not hidden.

**Steps**

1. `apps/web/ci-baseline.json`:

   ```json
   {
     "_about": "Ratchet for apps/web. .github/workflows/ci-web.yml fails if a count rises. Lower these when you fix errors; never raise them without an owner-approved deviation. Baseline measured at 99cc2d7.",
     "tsc_errors": 45,
     "eslint_errors": 543
   }
   ```

2. `.github/workflows/ci-web.yml`:
   - `on: [push, pull_request]`, `concurrency` keyed on `github.ref` with
     `cancel-in-progress: true`, matching `ci-python-fastapi.yml`'s shape.
   - `runs-on: ubuntu-latest`, `timeout-minutes: 20`.
   - `actions/checkout@v4`.
   - `actions/setup-node@v4` with `node-version: "22"` and
     `cache: npm`, `cache-dependency-path: apps/web/package-lock.json`.
     22 matches this machine (`node --version` → `v22.17.1`); `apps/web` has no
     `.nvmrc` and no `engines`, so pin it in the workflow and say why in a comment.
   - `npm ci` in `apps/web` (`apps/web/package-lock.json` is tracked, so `ci` works).
   - Three gate steps, each tagged `# agentsmith:gate` on its own line between
     `name:` and `run:` so `agentsmith`'s gate-step lister finds them and
     `run-the-gates-ci-lists` has a list to read (the tag is
     `~/.agent-framework/scripts/gate_steps.py:41`; a tag on a `uses:` step is an
     error, so tag only the `run:` steps):
     1. `"Unit (npm test)"` — `npm test`. **Blocking.**
     2. `"Type errors do not increase"` — run `npx tsc --noEmit`, count lines
        matching `error TS`, compare with `tsc_errors` from
        `apps/web/ci-baseline.json`, **exit 1 if greater**, and print both numbers
        either way. `tsc` exits non-zero, so capture its output rather than
        letting `set -e` kill the step.
     3. `"Lint errors do not increase"` — same against `eslint_errors`, parsing
        the `✖ N problems (E errors, W warnings)` summary line.
   - For steps 2 and 3, **also fail when the count cannot be determined** — an
     empty parse must not read as zero. `ambiguous-signals`: print
     `could not read the count` and exit 1.

3. Append a **Web CI** row to `docs/review-levers.md` § Repo gates naming
   `.github/workflows/ci-web.yml`, the three steps, and the ratchet file.

**Tests**

- `services/api/tests/test_ci_workflow_refs.py` gains:
  - `test_web_ci_runs_the_unit_gate` — parse `.github/workflows/ci-web.yml`,
    assert a step whose `run` contains `npm test` exists and that the job sets no
    `continue-on-error`.
  - `test_web_ci_baseline_is_readable` — `apps/web/ci-baseline.json` parses and
    both keys are non-negative integers.
  - `test_no_gate_step_is_tagged_on_a_uses_step` — for every workflow, no step
    carrying `# agentsmith:gate` has a `uses:` key.
- Prove the ratchet **can fail** (`guards-must-be-able-to-fail`): temporarily
  edit a local copy of `ci-baseline.json` to `{"tsc_errors": 0, "eslint_errors": 0}`,
  run the two steps' shell bodies by hand, confirm each exits 1, then discard the
  edit. Record the two exit codes in the review pass. **Do not commit the edit.**

**Commands / expected output**

```
cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS/apps/web
npm ci                        # expect: no error; node_modules present
npm test                      # expect: # pass 150 / # fail 0
npx tsc --noEmit 2>&1 | grep -c "error TS"      # expect: 45
npm run lint 2>&1 | tail -1                      # expect: ✖ 9256 problems (543 errors, 8713 warnings)
```

**Commit**

```
ci: add the frontend gate the levers doc called a gap

Design: .agent-rfc/designs/workshop-journey-remediation.md
Review: .agent-rfc/reviews/workshop-journey-remediation.md
```

**Done when** `ci-web.yml` exists with the three tagged steps; the ratchet file
is committed with 45/543; the three new tests pass; the two hand-run failure
checks exited 1; `docs/review-levers.md` has the Web CI row; **PB-113** is in the
backlog.

**Blocks:** the enforcement half of S6–S16. Every later slice adds its assertion
to `npm test`, which this job now runs on every push.

---

### S6 · Make the presenter and the standards comparison reachable — ✅ LANDED `e8b7f77` (2026-12-05)

**Fixes:** F1. **Levers:** `intuitive-journey`, `implemented-not-invoked`,
`no-redundant-artifacts`.
**Gated?** **Yes** (`apps/**`). Needs S1.

**Evidence, re-verified at `99cc2d7`**

- `apps/web/lib/constants/navigation.ts:36-96` — `WORKFLOW_STEPS` holds exactly
  seven entries: `scope`, `current-flow`, `data-model`, `target-state`,
  `gap-analysis`, `initiatives`, `handoff`. No `workshop`, no `reality`.
- `apps/web/lib/constants/navigation.ts:139-168` — `workflowStepHref` has a case
  per step and the `connectors` early return. No case for either.
- `apps/web/components/shell/app-header.tsx:79-104` — the action cluster is
  `{actions}`, `FunctionDirectoryPopover`, the Settings `Link`, `RoleSwitcher`,
  `ThemeToggle`. **`AppHeaderProps` already has an `actions?: React.ReactNode`**
  (`:27`) — there is a seam; nothing uses it for a Present entry.
- `grep -rn "}/workshop\|}/reality\|/workshop\"\|/reality\"" apps/web/{app,components,lib,e2e} --include="*.ts" --include="*.tsx"`
  → exactly 5 hits: `components/teleology/objectives-context-panel.tsx:48`,
  `components/reality/reality-workspace.tsx:235`, and three `page.goto` calls
  (`e2e/ask-show-and-tell.spec.ts:29`, `e2e/reality-scoped-edit.spec.ts:52`,
  `e2e/lib/demo-recording-flow.ts:307`).
- `grep -rn "ObjectivesContextPanel\|objectives-context-panel" apps/web --include="*.ts" --include="*.tsx"`
  → 3 hits, **all inside `objectives-context-panel.tsx` itself** (lines 9, 21, 30).
  No screen imports it.

**⚠ The review's "smallest fix" for F1 is wrong. Do not follow it.** It says to
*"render `ObjectivesContextPanel` on the process and ontology sidebars where the
step-2/3 designs placed it."* The approved designs did the **opposite**:

- `.agent-rfc/designs/wizard-step2-current-flow.md:72` — *"Removes premature
  `ObjectivesContextPanel` from Step 2 (objectives belong to Step 4 Target State)."*
  Same at `:33` and `:145`.
- `.agent-rfc/designs/wizard-step3-data-model-graph.md:42` — *"Remove
  `ObjectivesContextPanel` from Step 3."* Same at `:21` and `:97`
  (`no-redundant-artifacts`).

So the orphaning is **intended**, and re-rendering it would revert two approved
designs. The right owner for the Reality comparison is **Step 5**:
`.agent-rfc/designs/wizard-step5-gap-analysis.md:3-14` lists
`apps/web/components/reality/**` and `apps/web/app/engagements/[id]/reality/**` in
its own `scope`, and `:50` treats the Reality workspace as a "coupled compare" of
that step.

**Steps**

1. **Reality, reachable from Step 5.** In
   `apps/web/components/alignment/alignment-workspace.tsx`, beside the existing
   lowest-scores paragraph (`:284-287`), add one `Link` to
   `/engagements/${engagementId}/reality`, labelled
   **"Compare against the loaded baseline"**, styled with
   `buttonVariants({ variant: "outline", size: "sm" })` — the same primitive the
   Settings link uses at `app-header.tsx:92-99`
   (`matches-the-existing-component-language`). Not a competing CTA: Step 5's
   design forbids those (`:50`), so it sits in the body, not beside `WizardFooter`.
2. **Presenter, reachable from the header.** In
   `apps/web/components/shell/app-header.tsx`, add — only when `engagementId` is
   set, immediately before the Settings `Link` — a `Link` to
   `/engagements/${engagementId}/workshop` with visible text **"Present"**,
   `data-slot="present-link"` and `aria-label="Present this engagement"`.
   Rationale for a header action over a wizard step: `workshop-workspace.tsx:650-659`
   is a full-screen deck with its own chrome and an `Exit` back to the engagement
   home, which is a mode, not a step. See [`## Open questions`](#open-questions) Q2 —
   it does **not** block this slice; it decides whether this slice gets reworked.
3. **Delete the orphan.** `git rm apps/web/components/teleology/objectives-context-panel.tsx`.
   Before deleting, re-run the grep in the evidence block and confirm it still
   returns only the 3 self-hits. Its one useful behaviour — a route to `/reality`
   — now lives on the Step 5 screen.

**Tests** (both in `apps/web/lib/`, so `npm test` globs them)

- `apps/web/lib/constants/navigation.test.ts` — if the file exists, extend it;
  otherwise create it. `test("every WORKFLOW_STEPS entry resolves to a route")`:
  for each entry, `workflowStepHref("eng-x", step, "o2c")` returns a string
  starting `/engagements/eng-x/`. Assert `WORKFLOW_STEPS.length === 7` **first**,
  so an emptied array cannot pass vacuously (`test-that-cannot-fail`).
- `apps/web/lib/shell/present-link.test.ts` (new) —
  `test("the header offers a route to the presenter on engagement routes")`:
  read `components/shell/app-header.tsx` as text and assert it contains
  `` `/engagements/${engagementId}/workshop` `` and `data-slot="present-link"`.
  A source-text assertion is deliberate: this is the one-line test the review's
  P4 note asks for (§4, line 698) and `npm test` is `tsx --test` over `lib/`
  with no DOM renderer, so a render test is not available here. Say exactly that
  in the review pass rather than implying a rendered check.
- `test("no component imports the deleted objectives context panel")` in the same
  file — assert no file under `apps/web/{app,components,lib}` contains
  `objectives-context-panel`, and assert the file list walked is non-empty first.

**Commands / expected output**

```
cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS/apps/web && npm test
# expect: # fail 0, and # pass >= 153 (150 + the three new tests)
cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS/apps/web && npx tsc --noEmit 2>&1 | grep -c "error TS"
# expect: <= 45. If it rises, you introduced one — fix it, do not raise ci-baseline.json.
```

**Commit**

```
feat: reach the presenter and the baseline comparison by clicking

Design: .agent-rfc/designs/workshop-journey-remediation.md
Review: .agent-rfc/reviews/workshop-journey-remediation.md
```

**Done when** `grep -rn "}/workshop" apps/web/components` finds a hit in
`app-header.tsx`; `grep -rn "}/reality" apps/web/components` finds a hit in
`alignment-workspace.tsx`; `objectives-context-panel.tsx` is gone and nothing
references it; `npm test` green with ≥3 new tests; `tsc` count has not risen.

**Blocks:** S14 (the e2e journey can only be walked by clicking once these links
exist).

---

### S7 · Pass the engagement's function directory to the review route — ✅ LANDED `c43b0b3` (2026-12-05)

**Fixes:** F10. **Levers:** `single-source-of-truth`, `ambiguous-signals`,
`grep-for-siblings`, `aggregates-name-their-scope`.
**Gated?** **Yes**. Needs S1.

**Evidence, re-verified**

- `apps/web/app/engagements/[id]/review/page.tsx` passes `breadcrumbs`,
  `engagementId`, `loadedStream`, `currentStep="review"`, `title` — and neither
  `enterpriseFunctions` nor `functionUnits`.
- It is the only engagement route that omits them:
  `grep -c enterpriseFunctions` over the sibling `page.tsx` files →
  `review:0`, `alignment:2`, `initiatives:2`, `reality:1`, `settings:1`,
  `audit:1`, `connectors:1`.
- `apps/web/components/shell/app-header.tsx:81-85` renders
  `FunctionDirectoryPopover` with whatever it received.
- `apps/web/lib/constants/function-units.ts:138-151` →`:123-132` —
  `resolveEnterpriseFunctions(undefined, undefined)` falls through
  `functionUnitsFor(undefined)`, whose first branch returns the **full standard
  `FUNCTION_UNITS` library** when `units` is empty.
- `apps/web/components/shell/function-directory-popover.tsx:39` and `:48,:55`
  print `functions.length` into the trigger's accessible name and twice into the
  badge, so the fallback library's size shows as the engagement's count.

**Steps**

1. In `apps/web/app/engagements/[id]/review/page.tsx`, add to the `AppShell` call:
   `enterpriseFunctions={engagement.enterpriseFunctions}` and
   `functionUnits={engagement.functionUnits}` — the exact prop names and the exact
   source expressions used by `alignment/page.tsx` and `initiatives/page.tsx`.
   Read one of those first and match it; do not invent a shape.
2. Do **not** change `resolveEnterpriseFunctions`. Its fallback is correct for a
   legacy engagement with no config; the defect is a caller that passed nothing.

**Tests**

- `apps/web/lib/shell/engagement-route-props.test.ts` (new) —
  `test("every engagement route passes the function directory to AppShell")`:
  walk `apps/web/app/engagements/[id]/**/page.tsx`, and for each file whose text
  contains `<AppShell`, assert it also contains `enterpriseFunctions=`. Assert
  the walked list is non-empty and ≥7 files **before** the per-file assertion —
  this is the `grep-for-siblings` fix applied as a test, and the review says
  (F10) that applying it to PB-057's fix would have caught this site.
  If a route legitimately has no engagement in scope, allowlist it **by exact
  path** with a comment, never by a pattern.

**Commands / expected output**

```
cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS && \
  for d in review alignment initiatives reality settings audit connectors; do \
    printf "%s:%s\n" "$d" "$(grep -c enterpriseFunctions "apps/web/app/engagements/[id]/$d/page.tsx")"; done
# expect: review:1 (or 2), and every other row unchanged from 2/2/1/1/1/1
cd apps/web && npm test        # expect: # fail 0
```

**Commit**

```
fix: show the client's own functions on the sign-off screen

Design: .agent-rfc/designs/workshop-journey-remediation.md
Review: .agent-rfc/reviews/workshop-journey-remediation.md
```

**Done when** the grep row for `review` is ≥1, the new sibling test passes, and
`npm test` is green.

---

### S8 · Name the headline score what it measures — ✅ LANDED `3b962aa` (2026-12-06)

**Fixes:** F7. **Levers:** `one-verdict`, `ambiguous-signals`,
`aggregates-name-their-scope`, `docs-match-behaviour`.
**Gated?** **Yes**. Needs S1.

**Evidence, re-verified**

- `services/api/alignment_router.py:122-155` — `_score_unit` totals
  `goals_defined` (goals present 10 + ambitions present 10), `process_evidence`
  (`_ratio_points(step_count, 3, 20)`), `system_coverage`
  (`_ratio_points(steps_with_systems, step_count, 20)`), `ontology_coverage`
  (classes exist 10 + `_ratio_points(bpmn_linked_classes, ontology_classes, 10)`),
  `goal_traceability` (10 if any goal-linked class), `feedback_clear`. **Every
  term is a capture-coverage ratio.** None asks whether the thing captured serves
  the stated purpose.
- Presented as a judgement: `apps/web/components/alignment/score-badge.tsx:5-28`
  (`scoreTone`: ≥70 success, ≥40 warning, else error);
  `alignment-workspace.tsx:285-286` ("Lowest alignment scores first…");
  `reality-workspace.tsx:264` ("Alignment score ").
- Already honest at the drill-down:
  `alignment-detail-panel.tsx:26-37` — `BREAKDOWN_ROWS` names the six terms
  "Outcomes defined / Process steps mapped / Systems on steps / Data model
  coverage / Concept → outcome links / Feedback resolved".
- **Sibling the review did not name:** `alignment-heatmap.tsx:88` — a column
  header reading `Gap score`. Rename it too (`grep-for-siblings`).
- **Sibling that will break:** `apps/web/e2e/reality-scoped-edit.spec.ts:59` —
  `await expect(page.getByText("Alignment score")).toBeVisible();`. **This slice
  must update that selector in the same commit** or S14's e2e run goes red for a
  reason that has nothing to do with S14.

**Steps**

1. `reality-workspace.tsx:264` — `Alignment score ` → `Capture completeness `.
2. `alignment-workspace.tsx:285-286` — replace the paragraph with text that says
   what it ranks, e.g. *"Least-documented units first — the score is capture
   completeness, not a purpose verdict."* Keep it one sentence, keep
   `text-sm text-muted-foreground`.
3. `alignment-heatmap.tsx:88` — `Gap score` → `Capture completeness`.
4. `alignment-detail-panel.tsx` — add one line above `BREAKDOWN_ROWS`' rendering
   stating that the six terms are coverage measures. Do **not** rename the six
   row labels; they are already correct.
5. `services/api/alignment_router.py` — add a docstring line to `_score_unit`
   saying the total is capture coverage and that a purpose verdict is PB-109. No
   behaviour change, no field rename: `ScoreBreakdownModel`'s field names are on
   the wire and `alignment-detail-panel.tsx` reads them by key
   (`keyof AlignmentUnit["scoreBreakdown"]`), so renaming them is a contract
   change this slice does not make.
6. `apps/web/e2e/reality-scoped-edit.spec.ts:59` — update the expected text to
   `Capture completeness`.
7. Reserve the word "alignment" for a human verdict, and say where that verdict
   will live: **PB-109**.

**Tests**

- `apps/web/lib/alignment/score-vocabulary.test.ts` (new) —
  `test("no screen calls the coverage total an alignment score")`: walk
  `apps/web/{app,components}` for `.tsx`, assert none contains the literal
  `Alignment score` or `alignment scores first`. Assert the walked file count is
  ≥100 first. Allow `lib/alignment/gap-priority.ts`'s comment and the
  initiative-provenance strings (`initiative-card.tsx:39`,
  `initiatives-workspace.tsx:137,144,213,261`) **by exact path**, with a comment
  saying those describe the data source, not a verdict on a screen.

**Commands / expected output**

```
cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS && \
  grep -rn "Alignment score" apps/web --include="*.tsx" --include="*.ts" | grep -v node_modules
# expect: no output
cd apps/web && npm test    # expect: # fail 0
```

**Commit**

```
fix: call the coverage total capture completeness

Design: .agent-rfc/designs/workshop-journey-remediation.md
Review: .agent-rfc/reviews/workshop-journey-remediation.md
```

**Done when** the grep returns nothing, the e2e selector matches the new string,
and `npm test` is green.

---

### S9 · Confirm and rename the two unguarded destructive controls — ✅ LANDED `5924dfe` (2026-12-06)

**Fixes:** F8. **Levers:** `irreversible-needs-confirmation`,
`matches-the-existing-component-language`, `docs-match-behaviour`.
**Gated?** **Yes**. Needs S1.

**Evidence, re-verified**

- `apps/web/components/process/process-workspace.tsx:562-596` — an outline
  `Button` whose label (line 595) is **"Refresh steps from diagram"**, with no
  dialog: `onClick` goes straight to
  `processModelService.seedFromProcess(engagementId, streamType)`.
- `services/api/process_model_router.py:835` and `:865` call `_seed_from_tasks`
  (defined `:720`), which replaces the stream's steps — deleting every
  `ProcessStepRow`, then the `MethodRow`s those steps used, then those methods'
  `MethodParamRow`s, i.e. the input/output variable bindings.
- `apps/web/components/process-model/process-model-workspace.tsx:447-451` — the
  per-step `Trash2` button, `aria-label="Remove step"`, calls
  `processModelService.deleteStep(...)` on click with no dialog.
- The app already knows how: `apps/web/components/scope/enterprise-functions-directory.tsx:205-242`
  and `apps/web/components/scope/vertical-process-matrix.tsx:529-571`. **Read one
  of those two before writing a line** and reuse its `Dialog` wiring verbatim.

**Steps**

1. Wrap the "Refresh steps from diagram" control in the same confirm `Dialog`.
   Body text must name what is lost: *"This replaces every step, method and
   parameter for this process from the diagram's tasks. Actor, method and
   data-flow capture for this stream is deleted and cannot be undone."*
   Rename the button to **"Replace steps from diagram"** — `docs-match-behaviour`:
   "Refresh" promises a reload and performs a wipe.
2. Wrap the per-step `Trash2` in the same `Dialog`. Keep `aria-label="Remove step"`.
3. Both dialogs: the confirming button is the destructive one, `disabled={busy}`,
   and the cancel path closes without a write.
4. Do **not** change `_seed_from_tasks`. Its delete-before-write ordering is the
   F8 recovery gap, and preserving the last good state is **PB-111**'s job; this
   slice makes the trigger deliberate, which is the containment.

**Tests**

- `apps/web/lib/process/destructive-controls.test.ts` (new) —
  `test("every destructive process control is behind a confirm dialog")`: read
  `components/process/process-workspace.tsx` and
  `components/process-model/process-model-workspace.tsx` as text; assert each
  contains `Dialog` and that no `onClick` handler in the same file calls
  `seedFromProcess` or `deleteStep` on a `Button` that is not inside a
  `DialogTrigger`/`Dialog` block. If a text assertion cannot express the nesting
  cleanly, assert the weaker, honest thing — both file texts contain `Dialog` and
  the word `cannot be undone` — and **say in the review pass that the nesting was
  verified by reading, not by a test**. An over-claimed test is worse than a
  declared gap (`gate-integrity`).
- `test("the button says replace, not refresh")` — assert
  `process-workspace.tsx` contains `Replace steps from diagram` and does **not**
  contain `Refresh steps from diagram`.

**Commands / expected output**

```
cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS && \
  grep -rn "Refresh steps from diagram" apps/web --include="*.tsx"
# expect: no output
cd apps/web && npm test    # expect: # fail 0
```

**Manual check, and it must be recorded.** `npm test` has no DOM renderer, so the
dialog's behaviour cannot be asserted from `lib/`. Bring the stack up (0.6), run
`npm run dev -- -p 3001`, open a stream's process screen, click both controls,
and confirm each opens a dialog and that Cancel writes nothing. Write the result
into the review pass. **If the stack will not come up, say the controls were not
clicked** — do not mark Group 5 `checked` on an unclicked screen. That is exactly
the F12 defect.

**Commit**

```
fix: confirm before replacing steps or removing one

Design: .agent-rfc/designs/workshop-journey-remediation.md
Review: .agent-rfc/reviews/workshop-journey-remediation.md
```

**Done when** the grep returns nothing; the two tests pass; the review pass
records either the clicked result or the explicit "not clicked".

---

### S10 · Give a dismissed initiative a way back, and make Dismiss confirm — ✅ LANDED `cbf8c94` (2026-12-06)

**Fixes:** F6 (the reversible half) and **PB-061** (confirmation on Dismiss).
**Levers:** `irreversible-needs-confirmation`, `no-double-submit`,
`when-the-fallback-fails`, `backlog-discipline`.
**Gated?** **Yes**. Needs S1.

**Evidence, re-verified**

- `apps/web/components/initiatives/initiative-card.tsx:165` —
  `{canEdit && initiative.status === "draft" ? (` gates the Accept/Dismiss pair,
  so once a card is `accepted` or `dismissed` **both buttons disappear**.
- `services/api/solutions_router.py:29` —
  `OPTION_STATUSES = {"draft", "accepted", "dismissed"}`. **The API already
  accepts a return to `draft`**, so the UI is strictly more restrictive than the
  contract.
- `apps/web/components/initiatives/initiatives-workspace.tsx:285` —
  `onDismiss={(item) => void handleStatus(item, "dismissed")}` fires straight
  from the click; `handleStatus` (`:159-193`) has no confirmation.
- `services/api/solutions_router.py` write surface is exactly
  `set_option_status` (`:161`) and `set_initiative_status` (`:231`) — no create,
  no update. Manual authoring stays **PB-110**.
- `handleStatus` already guards re-entry with `setBusyId(initiative.id)` and the
  card takes `busy` — so `no-double-submit` is satisfied **for the status write**.
  Verify the new dialog does not bypass it.

**Steps**

1. `initiative-card.tsx:165` — change the gate to `{canEdit ? (` and render,
   per status:
   - `draft` → Accept + Dismiss, as now.
   - `accepted` → **"Return to draft"**.
   - `dismissed` → **"Restore"**.
   Both new controls call the existing status handler with `"draft"`.
2. Widen the handler's type: `initiatives-workspace.tsx:159-161`
   `status: "accepted" | "dismissed"` → `status: "accepted" | "dismissed" | "draft"`.
   Its success banner (`:181-188`) branches on `status === "accepted"`; add a
   `draft` branch so a restore does not report itself as a dismissal
   (`ambiguous-signals`).
3. Put **Dismiss** behind the same confirm `Dialog` used in S9, with a body that
   says what it costs: the card leaves the active list, and the narrative is the
   model's output that cannot be edited (PB-110). PB-061's owner decision
   (`docs/PRODUCT_BACKLOG.md:443`) is *required category plus required free
   text* — that is the **full** PB-061 shape and it needs a reason field the
   `set_initiative_status` endpoint does not have. **This slice ships the
   confirmation only** and leaves the mandatory reason on PB-061 with that note.
   Do not invent a reason field; do not silently close PB-061.
4. Apply the same two changes to the sibling the review named:
   `apps/web/components/alignment/solution-option-card.tsx`. **Open it first** and
   confirm it has the same status gate before changing it; if it does not, say so
   in the review pass and leave it (`grep-for-siblings` means follow the data, not
   assume the shape).

**Tests**

- `apps/web/lib/initiatives/status-transitions.test.ts` (new):
  - `test("every status a card can hold offers a next move")` — for each of
    `draft`, `accepted`, `dismissed`, assert `initiative-card.tsx`'s text names a
    control for it. Enumerate the statuses from one place so an added status is
    not silently uncovered.
  - `test("dismiss is behind a confirmation")` — assert `initiatives-workspace.tsx`
    or `initiative-card.tsx` contains `Dialog` and `cannot be undone`-class wording
    on the dismiss path.
- API side, `services/api/tests/` — add a test that
  `set_initiative_status` accepts `"draft"` for a row currently `dismissed` and
  returns it as `draft`. This is the `test-the-contract` pin for the claim that
  the API already allowed the transition. Run it with Postgres up (0.6).

**Commands / expected output**

```
cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS/apps/web && npm test
# expect: # fail 0
cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS && \
  uv run --with-requirements services/api/requirements.txt --with pytest -- \
  python -m pytest services/api/tests -k initiative_status -q
# expect, with Postgres up: all selected tests pass.
# With Postgres down: Connection refused — the slice is NOT verified; say so.
```

**Commit**

```
fix: let a dismissed initiative come back, and confirm the dismissal

Design: .agent-rfc/designs/workshop-journey-remediation.md
Review: .agent-rfc/reviews/workshop-journey-remediation.md
```

**Done when** all three statuses render a control; Dismiss opens a dialog; the
API test passes against a live Postgres; PB-061's row is updated to say the
confirmation landed and the mandatory reason did not.

---

### S11 · Stop the Steps tab from flattening a diagram it cannot represent — ✅ LANDED `1d05bfd` (2026-12-06)

**Fixes:** F2, containment half only. **Levers:** `single-source-of-truth`,
`one-catalog`, `out-of-order-and-repeated`, `failure-is-not-a-result`,
`guards-must-be-able-to-fail`.
**Gated?** **Yes**. Needs S1.

**Evidence, re-verified**

- `services/api/process_model_router.py:573` (add), `:605` (update), `:627`
  (delete) and `:793` (end of `_seed_from_tasks`) each call
  `_persist_generated_bpmn`.
- `_persist_generated_bpmn` (`:698-717`) overwrites `ProcessStateRow.bpmn_xml`
  wholesale. Its docstring says *"Keeps element_meta"* — true of the dict, false
  of its contents.
- `services/api/process_model_bpmn.py:17-27` → `linear_bpmn.render_linear_bpmn_xml`
  — the generated XML is lanes + one start event + N tasks in a line + one end
  event. No gateways, no branches, no message flows.
- Element ids change shape: `process_model_bpmn.py:21` emits
  `f"Step_{_safe(s['id'])}"`, while `element_meta` is keyed by element id
  (`services/api/process_router.py:189-231`, `meta[element_id]`) and read back by
  element id (`apps/web/components/process/process-workspace.tsx:231-237`,
  `apps/web/lib/process/stored-tasks.ts:37`,
  `apps/web/components/workshop/workshop-workspace.tsx:115`). So every function
  tag and system tag on the diagram stops resolving.
- `apps/web/components/bpmn/bpmn-editor.tsx:62-64` — the BPMN tab instantiates a
  full `BpmnModeler` with the stock palette, gateways included.
- The two writers sit behind two buttons on one screen,
  `apps/web/components/process/process-unified-workspace.tsx:90-107`, captioned
  *"Steps for actors and dataflow · BPMN is the stored, editable diagram"* — which
  reads as two views, not two writers.

**Steps**

1. **API, read-side only.** In `services/api/process_model_router.py`, add a pure
   helper `bpmn_has_non_task_flow_nodes(xml: str) -> bool` that parses the stored
   XML and returns `True` if any flow node is not `bpmn:task`, `bpmn:startEvent`
   or `bpmn:endEvent`. Use the repo's existing parse path (`bpmn_utils.py` —
   open it and reuse, do not add a parser; `search-before-writing`). Expose it on
   the process-model GET response as a boolean field, e.g.
   `stepsEditable: bool` plus `stepsBlockedReason: str | None`, following the
   Pydantic V2 `Field(alias=…)` convention already used at
   `process_router.py:60`.
2. **Client.** In `apps/web/components/process-model/process-model-workspace.tsx`,
   when `stepsEditable` is false: disable add, update, move and delete, and render
   a `StatusBanner variant="warning"` saying why —
   *"This diagram has gateways the Steps list cannot represent. Edit it on the
   BPMN tab."* Three distinct states must read differently
   (`failure-is-not-a-result`): editable, blocked-by-gateways, and not-loaded.
3. **Caption.** In `process-unified-workspace.tsx:104-106`, change the caption so
   it says the two tabs **both write** the same diagram — e.g. *"Both tabs write
   the stored diagram. Editing steps regenerates it as a straight line."*
4. Do **not** touch `_persist_generated_bpmn`'s overwrite or add an id map. The
   `element_meta` carry-across is **PB-111** and needs its own design: it touches
   `process_model_router.py`, `process_model_bpmn.py`, `ontology_router.py` and
   `comments_router.py`, and `docs/PRODUCT_ARCHIVE.md`'s PB-022 records the
   Steps→BPMN write as intended, so changing it is a contract decision, not a fix.

**Tests** — `services/api/tests/test_bpmn_step_guard.py` (new):

- `test_a_linear_diagram_is_editable` — XML from
  `process_model_bpmn.generate_bpmn` over two steps → helper returns `False`.
- `test_a_gateway_blocks_step_editing` — the same XML with one
  `<bpmn:exclusiveGateway>` inserted → helper returns `True`.
- `test_the_guard_can_fail` — assert the two cases above return **different**
  values, so a helper hard-wired to one answer fails
  (`guards-must-be-able-to-fail`, `test-that-cannot-fail`).

These are pure-function tests: they need **no Postgres**, so this slice is
verifiable on a cold machine. Say that in the review pass.

**Commands / expected output**

```
cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS && \
  uv run --with-requirements services/api/requirements.txt --with pytest -- \
  python -m pytest services/api/tests/test_bpmn_step_guard.py -q
# expect: 3 passed
cd apps/web && npm test        # expect: # fail 0
cd apps/web && npx tsc --noEmit 2>&1 | grep -c "error TS"   # expect: <= 45
```

**Commit**

```
fix: refuse a step edit that would flatten a branching diagram

Design: .agent-rfc/designs/workshop-journey-remediation.md
Review: .agent-rfc/reviews/workshop-journey-remediation.md
```

**Done when** the three tests pass; the Steps tab renders the blocked state for a
diagram with a gateway; the caption no longer implies two views; **PB-111** is in
the backlog with the id-map work named.

---

### S12 · Step 7: one name, and gated like its neighbours — ✅ LANDED `d8130d6` (2026-12-07)

**Fixes:** F13, F14. **Levers:** `docs-match-behaviour`, `intuitive-journey`.
**Gated?** **Yes**. Needs S1.

**Evidence, re-verified**

- `apps/web/lib/constants/navigation.ts:88-95` — step 7 is
  `label: "Sign-Off & Handoff"`, `shortLabel: "Sign-Off"`,
  `continueLabel: "Finish"`.
- `apps/web/app/engagements/[id]/review/page.tsx` — breadcrumb `"Review"`,
  `title: "Review and approve"`, `currentStep="review"`.
- `apps/web/components/shell/engagement-stepper.tsx:109-113` —
  `const enabled = item.step === "scope" || item.step === "handoff" || scopeReady || isCurrent;`
  so `handoff` is **unconditionally** enabled alongside `scope`, while steps 2–6
  gate on `scopeReady`.
- `docs/PRODUCT_BACKLOG.md:85` — **PB-105**, `handoff` route not built; the
  step-1 design deferred it as `wizard-step7-handoff`
  (`.agent-rfc/designs/wizard-step1-scope-directory.md:197` region).
- `apps/web/components/review/review-queue-table.tsx:71-74` — the empty state is
  already honest, so the cost of F14 is a wasted click, not a wrong screen.

**Steps**

1. `navigation.ts:90` — `"Sign-Off & Handoff"` → `"Review & Approve"`;
   `shortLabel` → `"Review"`; `continueLabel` → keep `"Finish"`. Add a comment
   naming **PB-105**: the name goes back to "Sign-Off & Handoff" when the handoff
   route lands. Do **not** rename the `step` key `"handoff"` — it is the canonical
   id (`docs/PRODUCT_BACKLOG.md:85`) and `normalizeWizardStep` maps the `review`
   alias onto it.
2. `engagement-stepper.tsx:109-113` — drop `item.step === "handoff" ||` so step 7
   gates on `scopeReady` like steps 2–6. `scope` stays unconditional.

**Tests** — extend `apps/web/lib/constants/navigation.test.ts` (or the
stepper's existing test file; find it with
`ls apps/web/lib/**/*stepper*.test.ts apps/web/lib/**/*shell*.test.ts` before
creating a new one — `no-redundant-artifacts`):

- `test("the stepper label matches the screen title")` — assert
  `WORKFLOW_STEPS` step 7's `label` equals the `title` string in
  `app/engagements/[id]/review/page.tsx`, read as text. This is the pin that
  makes a future divergence fail rather than drift.
- `test("only scope is reachable before scope is ready")` — exercise the enabled
  expression over all seven steps with `scopeReady: false`, `isCurrent: false`,
  and assert exactly one is enabled. Assert the step count is 7 first.

**Commands / expected output**

```
cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS && \
  grep -n "Sign-Off & Handoff" apps/web/lib/constants/navigation.ts
# expect: no output
cd apps/web && npm test    # expect: # fail 0
```

**Commit**

```
fix: name step seven what its screen does, and gate it

Design: .agent-rfc/designs/workshop-journey-remediation.md
Review: .agent-rfc/reviews/workshop-journey-remediation.md
```

**Done when** the grep returns nothing; both tests pass; PB-105's row records
that the label reverts when the route lands.

---

### S13 · Presenter: give keyboard users their keys back, and the stage its room — ✅ LANDED `60daade` (2026-12-07)

**Fixes:** F15 (**PB-063**), F16, F17. **Levers:**
`keyboard-and-screen-reader-operable`, `works-at-real-viewport-sizes`,
`matches-the-existing-component-language`.
**Gated?** **Yes**. Needs S1 (and S6, or this screen stays reachable only by URL).

**Evidence, re-verified**

- `apps/web/components/workshop/workshop-workspace.tsx:185-205` — the global
  `keydown` handler exempts only `target.tagName === "TEXTAREA"` and `"INPUT"`,
  then `event.preventDefault()`s `" "`, `ArrowRight` and `ArrowLeft`. A focused
  `<button>`, a Base UI `Select` trigger or a checkbox therefore cannot be
  activated by keyboard mid-session. This is **PB-063** verbatim
  (`docs/PRODUCT_BACKLOG.md:94`).
- `:684` agenda rail — `className="hidden w-56 … lg:block"` (was `:687` before
  `b667baa`; the Ask rail is `:794` and the parking lot `:811-819`).
- `:797` Ask rail — `className="hidden w-80 … xl:block"`. Below **1280px** the
  rail that drives the facilitation is hidden with **no alternative entry point**.
- `:814-822` parking lot — `w-80`, **no breakpoint**, rendered whenever
  `showParkingLot` is true, so it opens at full width at any size.
- `:827-829` in `process-model-workspace.tsx` (F17) — an `X` `Button` that removes
  a method parameter, **no `aria-label`**. Its siblings at `:447-451` and `:879`
  do carry labels, so this is an omission, not a house style.

**Steps**

1. ~~**F15 / PB-063.**~~ **STRUCK — done, on `main`.** Commit `b667baa`
   (replayed from branch `claude/beautiful-kapitsa-d578d8`) fixed this:
   `workshopKeyIntent` in `apps/web/lib/workshop/key-intent.ts` (100 lines,
   164 lines of test in `key-intent.test.ts`) decides before the slides move and
   exempts native controls, `contenteditable`, ARIA widget roles that own Space
   or an arrow, and any node inside one — broader than the `closest()` selector
   this step proposed. PB-063 is archived on that branch
(`docs/PRODUCT_ARCHIVE.md`). Confirm with
   `git log --oneline -1 -- apps/web/lib/workshop/key-intent.ts` (expect
   `b667baa`) and move on. Do steps 2 and 3.
2. **F16.** Give the Ask rail the parking lot's toggle treatment: a header
   control, state in the same shape as `showParkingLot`, and make the two
   **mutually exclusive below `2xl`** so 224 + 320 + 320 px of rails cannot
   co-occupy a 1280px projector. The Ask rail must have an entry point at every
   width — that is the reachability defect, distinct from **PB-093**'s
   projector-safe theme. Note in the commit body that PB-093 stays open.
   *Not measured:* the review's "roughly 400px of stage" is computed from
   Tailwind classes, not a rendered page. Do not restate it as measured.
3. **F17.** `process-model-workspace.tsx:827` — add
   `aria-label="Remove parameter"`.

**Tests** — `apps/web/lib/workshop/key-handler.test.ts` (new):

- Extract the "should this key event be ignored?" predicate from the effect into
  an exported pure function in `apps/web/lib/workshop/` so it can be tested
  (`one-verdict`: pass the verdict, do not re-derive the selector in a test).
  Then: `test("a focused button keeps its Space")` and
  `test("the stage still advances from the body")` — the predicate returns `true`
  for a synthetic target whose `closest` matches `button`, `false` for one that
  matches nothing. Assert the two differ.
- `apps/web/lib/workshop/rails.test.ts` (new) —
  `test("the ask rail has an entry point at every width")`: read
  `workshop-workspace.tsx` as text, assert the Ask rail's `aside` no longer
  carries `xl:block` and that a toggle control for it exists.
- `apps/web/lib/a11y/icon-button-labels.test.ts` (new) —
  `test("every icon-only button carries a label")`: walk
  `apps/web/components/**/*.tsx`, find `<Button size="icon"` occurrences, and
  assert each has `aria-label` within the element. Assert the match count is ≥10
  first, so a broken regex reads as broken rather than as clean
  (`check-that-fires-on-everything`). Allowlist by exact path only, with a reason.

**Commands / expected output**

```
cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS && \
  grep -n 'size="icon"' apps/web/components/process-model/process-model-workspace.tsx | head
# then confirm every one of those lines, or the element it opens, carries aria-label
cd apps/web && npm test    # expect: # fail 0
```

**Manual check, and it must be recorded.** The three Group 5 levers
`keyboard-and-screen-reader-operable`, `works-at-real-viewport-sizes` and
`matches-the-existing-component-language` are **not mechanically checkable from
this repo's tooling** (`~/.agent-framework/docs/validation-checklist.md` Step 2.4).
Declare them explicitly in the Sign-off: either walk them in a browser at 1280px
and 1440px and record what you saw, or mark Group 5 `[x] gap: keyboard and
viewport levers not walked — no renderer in `npm test`, screen not opened`.
**An unchecked lever and a satisfied one must not read the same way.**

**Commit**

```
fix: stop the presenter stealing Space, and keep the Ask rail reachable

Design: .agent-rfc/designs/workshop-journey-remediation.md
Review: .agent-rfc/reviews/workshop-journey-remediation.md
```

**Done when** the predicate tests pass; the Ask rail has a width-independent
entry point; the `X` carries a label; **PB-063** is archived with this evidence
and **PB-093** is still open and says so.

---

### S14 · Repair the e2e journey, and stop the six wizard reviews over-claiming — ✅ LANDED `1af620a` (2026-12-09)

**Fixes:** F11, F12. **Levers:** `run-the-gates-ci-lists`, `gate-integrity`,
`docs-match-behaviour`, `fixture-truth`, `ambiguous-signals`.
**Gated?** **Mixed.** `apps/web/e2e/**` is gated; `.agent-rfc/**` and `docs/**`
are not. Keep them in **one** commit with trailers — the trailers are harmless on
ungated files and splitting would put the review-record edits in a commit that
does not carry the code they vouch for.
**Needs S6** (the links the flow will click) and **S8** (the renamed score string).

**Evidence, re-verified.** `apps/web/e2e/lib/demo-recording-flow.ts` targets
controls that are gone. Line numbers confirmed by grep at `99cc2d7`:

| Selector | Line(s) | In the UI? |
|---|---|---|
| `button "Load baseline"` | `50`, `56` | Only `components/engagements/agent-schedule-panel.tsx`; the step-1 matrix replaced per-card loading by design |
| text `"Loading ontology from Fuseki…"` | `87` | **absent** (now "Loading data model…", per the step-3 design) |
| text `"Stream teleology"` | `102`, `297` | **absent** |
| placeholder `"Add goal…"` | `103`, `104` | **absent** |
| `button "Save row"` | `106` | **absent** |
| `button "Edit process"` | `138` | Only on `app/engagements/[id]/streams/[streamId]/page.tsx`, not the list |
| `link "Continue to teleology"` | `150` | **absent** — removed by the step-3 design (`:42`) |
| `link "Reality ↔ Objectives"` | `155` | the string is a heading in `reality-workspace.tsx`, never a link |
| `link "Workshop mode"` | `167` | **absent** (the text is now "Present this stream", `reality-workspace.tsx:242` region) |
| `button "Download PDF"`, `link "View audit trail"` on Overview | `237`, `241` | only `components/engagements/engagement-exports-card.tsx`, rendered solely by `settings-governance-workspace.tsx:83` |

**Correction to the review's blast radius.** The review says the stale helper is
*"driven by `demo-script.spec.ts` and `consultant-flow.spec.ts`"*. It is imported
by **eight** specs:

```
$ grep -rln "demo-recording-flow" apps/web/e2e/
seed-promote.spec.ts  sso-required.spec.ts  ask-show-and-tell.spec.ts
demo-script.spec.ts   process-actor-method.spec.ts
consultant-parallel-discovery.spec.ts  consultant-flow.spec.ts
reality-scoped-edit.spec.ts
```

Which import what (verified):
`runDemoRecordingFlow` → `consultant-flow.spec.ts`, `demo-script.spec.ts`;
`runParallelConsultantDiscovery` → `consultant-parallel-discovery.spec.ts`
(**also stale**, at `:297` and `:309`);
`createEngagementViaUi` → `sso-required.spec.ts`;
`pickOption` → the remaining four. The last two helpers are clean. **Do not
rewrite what four specs depend on.**

`apps/web/playwright.config.ts:27-31` — the `chromium` project only
`testIgnore`s `sso-required.spec.ts`, so both stale specs are in the default run.

**Steps**

1. Bring the stack up (0.6) and run the chromium project. **You cannot repair a
   selector you have not seen fail.**
2. Repair, in `apps/web/e2e/lib/demo-recording-flow.ts` only:
   - `loadO2cAndP2pBaselines` (`:46-60`) — replace the per-card
     `"Load baseline"` clicks with the controls the step-1 matrix actually
     carries. Read `apps/web/components/scope/vertical-process-matrix.tsx` and
     `apps/web/components/scope/scope-directory-workspace.tsx` first and take the
     real accessible names from the source, not from memory.
   - `discoverOntology` (`:86-100`) — `"Loading ontology from Fuseki…"` → the
     string the step-3 workspace renders. Read
     `apps/web/components/ontology/ontology-workspace.tsx` for it.
   - `discoverTeleology` (`:101-113`) — replace `"Stream teleology"`,
     `"Add goal…"` and `"Save row"` with the step-4 workspace's real controls
     (`apps/web/components/teleology/teleology-workspace.tsx`).
   - `runDemoRecordingFlow` (`:114-258`) — `:138` use the card's real edit
     affordance; `:150` navigate with `WizardFooter`'s Continue instead of the
     removed header link; `:155` click the **new** Step 5 link from S6
     ("Compare against the loaded baseline"); `:167` click the **new** header
     "Present" from S6; `:237,:241` either move the export assertions to the
     Settings route where `engagement-exports-card.tsx` is actually rendered, or
     delete them and say which, in a comment.
   - `runParallelConsultantDiscovery` (`:259-…`) — `:297` the same teleology
     string; `:307-309` replace the `page.goto` to `/reality` with a **click**, so
     the suite stops hiding F1-class defects.
3. **Replace every `page.goto` that bypasses the chrome**, in this helper and in
   `ask-show-and-tell.spec.ts:29` and `reality-scoped-edit.spec.ts:52`, with a
   click — **except** where a spec's whole point is a direct-URL entry, which it
   must then say in a comment. The review's own F11 verdict is that the suite
   *"hides this because it navigates by URL"*; leaving the `goto`s in place
   leaves the gate unable to fail.
4. **F12 — the six wizard reviews.** For each of
   `.agent-rfc/reviews/wizard-step{1..6}-*.md`, open its `## Sign-off` block.
   Where `Group 5 · Intuitive UI` reads `[x] checked`, split it per
   `~/.agent-framework/docs/validation-checklist.md` Step 2.4: mark the levers
   actually walked, and declare the three that cannot be walked from this repo's
   tooling. `.agent-rfc/reviews/wizard-step3-data-model-graph.md:16-23` is the
   worked case — its Pass 1 evidence (`:7-13`) says *"The graph was still
   loading"* on a **loaded-template** stream, so the custom-process empty state
   the design added (`.agent-rfc/designs/wizard-step3-data-model-graph.md:46`) was
   never opened. **Do not change any pass's finding count** — rewriting history
   is the opposite of this fix. Add a new, dated pass if you need to record
   something new.
5. Record which gate runs the e2e suite, in `docs/review-levers.md` § Repo gates:
   today, **none** — it is a local-only gate. Say so plainly; adding Playwright to
   CI (browsers, Postgres, Fuseki, Keycloak services) is its own slice and is
   **out of scope here** (see [`## 3`](#3--what-this-plan-does-not-cover)).

**Commands / expected output**

```
cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS
docker compose up -d postgres fuseki
cd apps/web && npx playwright test --project=chromium
# before: consultant-flow.spec.ts and demo-script.spec.ts fail on the selectors above
# after:  both pass, or each remaining failure is named in the review pass with its cause
cd apps/web && npm test        # expect: # fail 0
```

**If Docker will not run:** this slice **cannot be completed**. Stop, say so, and
leave `demo-recording-flow.ts` untouched — a repaired selector that nobody ran is
`fixture-truth` run backwards. Do the `.agent-rfc` half (step 4) as its own
ungated commit and hold the rest.

**Commit**

```
test: walk the journey by clicking, not by URL

Design: .agent-rfc/designs/workshop-journey-remediation.md
Review: .agent-rfc/reviews/workshop-journey-remediation.md
```

**Done when** `npx playwright test --project=chromium` is green, or every
remaining failure is named with its cause; no `page.goto` into an engagement
sub-route survives without a comment saying why; the six wizard reviews' Group 5
lines distinguish walked from unwalked levers; the levers doc says which gate
runs e2e (none).

---

### S15 · One BPMN command, one save — and a precondition on the write — ✅ LANDED `63ac173` (2026-12-10)

**Fixes:** F9. **Levers:** `no-double-submit`, `out-of-order-and-repeated`,
`provenance-and-precedence`, `two-owners-two-cadences`.
**Gated?** **Yes**. Needs S1. Size **M** — the largest slice here.

**Evidence, re-verified**

- `apps/web/components/bpmn/bpmn-editor.tsx:87-101` — `handleChanged` runs
  `modeler.saveXML({ format: true })` then `onXmlChangeRef.current(result.xml)`,
  wired to `eventBus.on("commandStack.changed", …)`. bpmn-js fires that on every
  command: a move, a rename, a connection.
- `apps/web/components/process/process-workspace.tsx:466-480` —
  `handleXmlChange` sets `processState.bpmnXml`, then
  `await processService.saveXml(...)`, then `await runGapAnalysis()`. **No
  debounce, no coalescing, no in-flight guard.**
- `apps/web/components/process/process-workspace.tsx:657` feeds that same state
  back as `xml={processState.bpmnXml}`, and `xml` is in the editor effect's
  dependency list (`bpmn-editor.tsx:112` — `[readOnly, xml]`) whose cleanup is
  `modeler.destroy()` (`:108-111`). So **each command tears down and re-imports
  the modeler**, discarding selection, zoom and scroll. The `key` on
  `BpmnEditor` (`:656`) does not include `xml`, so the remount comes from the
  effect dep, not the key.
- `services/api/process_router.py:156-182` — `save_xml` sets
  `row.bpmn_xml = payload.bpmn_xml` and `row.updated_at = now_iso()` with **no
  version, etag or `updated_at` precondition**, and writes one audit row per
  command. `apps/web/e2e/consultant-parallel-discovery.spec.ts` exercises two
  consultants on one stream, so last-write-wins is reachable.

**Steps**

1. **Debounce.** Coalesce `handleXmlChange` on a ~750 ms trailing edge, with an
   in-flight guard so a save that is still running does not race its successor.
   Keep the existing rollback (`previousXml`, `:470,:481-486`) correct across the
   coalesced window: on failure, restore the last **server-acknowledged** XML, not
   the last keystroke. `when-the-fallback-fails` — write down where control goes
   when the restore itself races a new command.
2. **Stop the remount.** Remove `xml` from the editor effect's dependency list and
   hold the initial XML in a ref, importing it once per mount; drive later
   external changes through an imperative method on the existing `ref`
   (`bpmn-editor.tsx` already uses `forwardRef`/`modelerRef`). Keep
   `[readOnly]` in the deps so a role change still rebuilds the right modeler
   class (`NavigatedViewer` vs `BpmnModeler`, `:62-64`).
3. **Precondition.** Add an optional `updated_at` (or `expectedUpdatedAt`) field
   to `SaveXmlRequest` and have `save_xml` return **409** when it is present and
   does not match `row.updated_at`. Optional, so existing callers keep working —
   `two-owners-two-cadences`: web and API ship independently, so the wire needs a
   compatibility window, and this slice must state it in the design's
   `## Approach`. Client sends the value it last received; on 409 it surfaces a
   `StatusBanner variant="error"` naming the conflict and offering a reload. A
   silent overwrite is what this slice exists to stop.
4. **Audit volume.** One audit row per command is the same defect wearing a
   different hat; after debouncing, confirm the row count per edit session falls.
   Record the before/after count in the review pass.

**Tests**

- `apps/web/lib/process/xml-save-coalesce.test.ts` (new) — extract the coalescing
  into a pure, exported helper in `apps/web/lib/process/` and test it: N calls
  inside the window produce **one** invocation with the **last** payload; a call
  after the window produces a second. `test("a second command during an
  in-flight save does not produce two writes")` is the `no-double-submit` pin.
- `services/api/tests/test_process_xml_precondition.py` (new):
  - `test_a_matching_precondition_saves`
  - `test_a_stale_precondition_is_409`
  - `test_no_precondition_still_saves` (the compatibility window)
  - `test_the_precondition_can_fail` — assert the matching and stale cases return
    **different** statuses.
  Needs Postgres (0.6).

**Commands / expected output**

```
cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS && docker compose up -d postgres fuseki && \
  uv run --with-requirements services/api/requirements.txt --with pytest -- \
  python -m pytest services/api/tests/test_process_xml_precondition.py -q
# expect: 4 passed
cd apps/web && npm test        # expect: # fail 0
cd apps/web && npx tsc --noEmit 2>&1 | grep -c "error TS"   # expect: <= 45
```

**Manual check.** Open a stream's BPMN tab with the stack up, drag a task, and
confirm the viewport does **not** jump back to default. Record it. If the stack
will not come up, the remount fix is **unverified** — say so; it is the half of
this slice a test cannot reach.

**Commit**

```
fix: coalesce the bpmn save and refuse a stale overwrite

Design: .agent-rfc/designs/workshop-journey-remediation.md
Review: .agent-rfc/reviews/workshop-journey-remediation.md
```

**Done when** the coalescing tests pass; the four API tests pass against a live
Postgres; the manual viewport check is recorded (or explicitly declared
unverified); the design's `## Approach` states the `updated_at` compatibility
window.

---

### S16 · Let a consultant add a business concept — ✅ LANDED `747bdb6` (2026-12-28)

**As built** (`.agent-rfc/designs/ontology-add-concept.md`). The evidence below held,
and measuring it found more: **"Save concept" had never worked** (invalid SPARQL, 400
on every save), so it is repaired here. The owner decided on 2026-12-28 that a name is
refused in any process of the engagement, that the engagement's own functions are
accepted, that removing a concept is its own row (PB-156), and that the in-memory
store is the next slice (PB-155). `ontology-service.ts` has 16 methods.

**Fixes:** F3. **Levers:** `declared-vs-enforced`, `intuitive-journey`,
`validate-on-the-receiving-side`, `docs-match-behaviour`.
**Gated?** **Yes.** ⚠ **This slice needs its OWN design record** —
`.agent-rfc/designs/ontology-add-concept.md` — because it adds an API endpoint and
is outside the S1 design's `## Approach`. Write it with `agentsmith design new
ontology-add-concept --scope services/api/ontology_router.py --scope
services/api/fuseki_client.py --scope 'apps/web/lib/api/**' --scope
'apps/web/components/ontology/**' --scope 'services/api/tests/**'`, answer all 14
pillars, then build. Needs S1 only for ordering, not for cover.
⚠ **`services/api/fuseki_client.py` moved under you.** It is in that scope and
gained 38 lines from `86cbf7b` (PB-064, engagement delete clearing graphs), which
landed on `main` on 2026-12-05. `main` at `f3ea3fa` is the version to read; the
evidence below was re-verified against it.

**Evidence, re-verified**

- `apps/web/lib/api/ontology-service.ts` — all **15** methods: `health`,
  `listBaselines`, `initialize`, `searchThesaurus`, `mapConcept`, `unmapConcept`,
  `promoteSeed`, `demoteSeed`, `getGraph`, `updateClass`, `validateStream`,
  `linkBpmnElement`, `linkGoal`, `unlinkGoal`, `unlinkBpmnElement`. **None
  creates a class.**
- `services/api/ontology_router.py` write surface, by decorator line:
  `POST …/initialize` (84), `PATCH …/classes` (240), `POST …/validate` (290),
  `POST …/links` (357), `POST …/links/unlink` (387),
  `POST …/concept-mapping` (415), `POST …/concept-mapping/remove` (437),
  `POST …/seeds/promote` (460), `POST …/seeds/demote` (486),
  `POST …/goal-links` (512), `POST …/goal-links/remove` (533).
  **There is no `POST …/classes`.** `update_class` resolves through
  `_require_class_scope` → `_class_or_404`, which 404s an unknown URI, so PATCH
  cannot create either; `promote_seed` requires an existing `class_uri`.
- `grep -rn "createClass\|addClass\|newClass\|Add concept\|New concept" apps/web/{app,components,lib} --include="*.ts" --include="*.tsx"`
  → **0 hits**.
- The approved design asked for exactly this:
  `.agent-rfc/designs/wizard-step3-data-model-graph.md:46` — *"Custom origin:
  empty-graph empty state — `\"Custom process — add business concepts here\"`"*.
- What shipped: `apps/web/components/ontology/ontology-workspace.tsx:657-662` —
  a `StatusBanner variant="info"` reading *"Custom process — start from this seed
  concept, or link steps as you grow the model."* The screen invites the
  consultant to grow a model the API will not let them grow.

**Steps**

1. **Fix the lie first, in the same commit.** Until the control exists, the string
   at `ontology-workspace.tsx:660` must stop promising it. Then, with the control,
   make it the design's wording.
2. `POST /api/v1/ontology/{engagement_id}/{stream_type}/classes` taking a label
   and an owner function, validated through the existing SHACL path —
   `build_class_candidate_graph`, already imported at
   `services/api/ontology_router.py:36` and used at `:226` and `:261`. **Reuse
   it** (`search-before-writing`, `use-existing-apis`); do not add a second
   validation route. Validate the stream with `validate_stream_or_custom`, the
   helper the step-3 design standardised on.
3. `ontology-service.ts` — a `createClass` method matching the file's existing
   method shape. Read two neighbours before writing it.
4. `ontology-workspace.tsx` / `owl-class-panel.tsx` — an **"Add business
   concept"** control in the inspector. Three states must read differently
   (`failure-is-not-a-result`): created, rejected by SHACL (show the violation
   through the existing `ShaclViolationsPanel`, line 655), and service
   unavailable.

**Tests** — `services/api/tests/test_ontology_add_class.py` (new):

- `test_a_new_class_is_created_and_readable` — create, then `getGraph` returns it.
- `test_a_class_that_fails_shacl_is_rejected` — the candidate graph path refuses
  it and the graph is unchanged.
- `test_a_custom_stream_accepts_a_second_concept` — the exact F3 scenario: a
  custom process that starts with one seed concept gains a second. This is the
  test that would have failed before the fix.
- `test_the_validation_can_fail` — the valid and invalid cases return
  **different** statuses.

Plus `apps/web/lib/api/ontology-service.test.ts` — assert the service exposes
`createClass` and that the method count rose from 15 to 16, so a silent removal
fails.

**Commands / expected output**

```
cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS && docker compose up -d postgres fuseki && \
  uv run --with-requirements services/api/requirements.txt --with pytest -- \
  python -m pytest services/api/tests/test_ontology_add_class.py services/api/tests/test_ontology_shacl.py -q
# expect: 4 new passed, and test_ontology_shacl.py still green
cd apps/web && npm test        # expect: # fail 0
```

**Commit**

```
feat: add a business concept to the data model

Design: .agent-rfc/designs/ontology-add-concept.md
Review: .agent-rfc/reviews/ontology-add-concept.md
```

**Done when** `POST …/classes` exists and is SHACL-validated; `createClass` is on
the service; the inspector has the control; the four API tests and
`test_ontology_shacl.py` pass against a live Fuseki; the `:660` string matches
what the screen can do.

---

## 2 · The five invariants

For each: what exists today, what has to be built, where it lives (per the 0.8
rule), what makes it unbypassable, and the independent check.

### Where any of this can live at all

`.githooks/{chain,commit-msg,pre-commit,pre-push,process-gate}` all carry the
header *"Copied verbatim into every repo that adopts the process gates"* and are
re-rendered by `agentsmith sync`. `providers.json` declares
`"gate": {"command": "agentsmith gate", "version": "^3", "setup":
"bobbyaqlaar/AgentSmith/.github/actions/setup-agentsmith@v3.0.0"}` and
`declared-contract` reports **3**, so both the commit and push events go to the
**provider** and *"none of them then falls back: no decision refuses"*. CI
installs the pinned release.

**Therefore a hook edited in this repo does not bind CI, and `agentsmith sync`
overwrites it.** Four of the five invariants are AgentSmith work, and
`governance-enforcement-tenant.md:20` records **"Owner decision 2026-09-17: no
further AgentSmith work. G2–G7 are paused."** That is **owner prerequisite O3**.

Installed framework is **4.0.1** while `providers.json` pins `"version": "^3"`
and the CI setup action `@v3.0.0`. Flagged, not acted on: reconciling those is an
`.agenticframework/**` change and therefore gated and owner-facing.

### I · Unknown unless certain

- **Independent check:** GitHub's own expression library, over ~50,000 generated
  expressions.
- **What exists:** `~/.agent-framework/scripts/gate_steps.py:54-65` — `_EXPRESSIONS`
  is a hand-written table of the six GitHub expressions that have an honest local
  answer, and its comment says *"Everything else makes the step skipped, by
  name."* That is the invariant's **behaviour**, correctly implemented.
- **What is missing:** the generated sweep. `grep -n "50_000\|50000\|random\|hypothesis\|generated" ~/.agent-framework/scripts/test/test_gate_steps.py`
  → the only hit is the generated-table test at `:310-320`. **There is no
  expression-corpus test anywhere**, and the repo under remediation has no
  expression evaluator to test.
- **Where it would live:** AgentSmith, beside `gate_steps.py`. **Not here**
  (0.8 rule 4).
- **Unbypassable by:** nothing yet in OTS. The nearest thing this plan ships is
  S4's `test_every_called_workflow_exists`, which makes one class of
  unresolvable-workflow reference fail rather than silently produce a
  never-running job. That is a real instance of the invariant, at one site.
- **Status: `gap — PB-114`.** Blocked on O3.

### II · Judge the whole range

- **Independent check:** 11 kinds of change × 9 commit shapes (merge, rename,
  squash, shallow base…) against the real hook; one function used by both the
  hook and CI, plus a test keeping range rules out of the per-commit check.
- **What exists:** this one is **substantially real**.
  `.githooks/commit-msg` and `.githooks/pre-commit`/`pre-push` both call
  `.githooks/process-gate`, which routes `commit`, `push` and `ci` to **the same
  declared provider** at contract 3 — one implementation, three callers, by
  construction. `~/.agent-framework/scripts/gate_steps.py:72-85` documents the
  range bug this was built for: `_merge_base` is *"where this branch left the
  BASE branch"*, not `@{upstream}`, because the two differ in both directions and
  once everything was pushed *"the range was EMPTY — `Checked 0 commit(s)` printed
  beside `gates: 1 passed`"* — a `test-that-cannot-fail` in the wild.
  `agentsmith-gates.yml` passes `github.event.pull_request.base.sha ||
  github.event.before`, with the all-zeros new-branch case handled.
- **What is missing:** the 11×9 matrix test. `~/.agent-framework/scripts/test/`
  has `test_gate_sweep.py`, `test_gate_contract_v3.py` and `test_first_commit.py`,
  but no commit-shape matrix.
- **Where it would live:** AgentSmith.
- **Unbypassable by:** `.githooks/pre-push` → `process-gate sweep`, which the
  file's own header says means *"what a push sends is exactly what the sweep has
  checked, so a bypass cannot reach the remote while this hook is armed"*; plus
  `.github/workflows/agentsmith-gates.yml`, which runs on `push` **and**
  `pull_request` and is *"the check no clone can skip"*. On `--no-verify`:
  `.githooks/pre-commit` runs `process-gate sweep --report`, which judges *"every
  commit already in this repo that never met a gate — `--no-verify`, an unarmed
  clone, a rebase, a cherry-pick"*, and `pre-push` blocks the push until those are
  repaired.
- **Status: behaviour `applies`; the matrix test is `gap — PB-114`.**

### III · Rebuild, don't add

- **Independent check:** random edit sequences — an incremental build must equal a
  build from nothing.
- **What exists:** `~/.agent-framework/scripts/verify_system.py:948-990`
  (`check_kg_fresh`, `check_kg`) with flags `--check-kg` and `--check-kg-fresh`
  (registered at `:1309-1310`), plus `scripts/test/test_kg_drift_gate.py:165-188`,
  which asserts the regeneration *"must force a full re-parse"*. OTS reaches it
  through `bash .githooks/process-gate kg check`, wired as a **blocking** step in
  `ci-python-fastapi.yml`. The committed graph carries **no timestamps** — verified:
  `generated_at` is absent from `.agent-rfc/fixtures/knowledge_graph.json`.
  **This invariant is the one that is genuinely live here.**
- **What is missing:** the random-edit-sequence check; and in this repo, a graph
  that was actually current. It was **stale at `99cc2d7` by 3799+/5324−**, with 44
  `scripts/**` and 41 `runtime/**` nodes for paths where `git ls-files` returns 0
  — so the committed graph maps a tree CI does not have. **S2 closes that.**
- **Where it lives:** the checker in AgentSmith (already there); the **committed
  artefact** is `.agent-rfc/fixtures/knowledge_graph.json`, which is this repo's.
- **Unbypassable by:** the CI step. It has no `continue-on-error` and no
  `|| true`, so it **fails rather than skips**. `--no-verify` is irrelevant: this
  one is enforced in CI, not in a hook.
- **Status: `applies` after S2.** The random-sequence check is `gap — PB-114`.
  **Standing obligation:** rebuild and commit the graph in every slice's commit
  (S2's carry-forward).

### IV · Verify where it will run

- **Independent check:** `scripts/ci_tree.py` runs the suite in a one-commit,
  tagless copy of what is staged; the pre-push hook requires a stamp from that
  run; collection tests catch code after `process.exit`.
- **What exists: nothing, in either repo.**
  - `ls scripts/ci_tree.py` in OTS → `No such file or directory`.
  - `ls ~/.agent-framework/scripts/ci_tree.py` → `No such file or directory`.
  - `grep -rn "tagless\|one-commit\|stamp" ~/.agent-framework/scripts/*.py` → no
    hit describing such a mechanism.
  - `.githooks/pre-push` reads **only** `process-gate sweep`. There is no stamp.
  - The nearest existing thing is `~/.agent-framework/scripts/vouched_files.py`,
    which hashes the **staged** blob rather than the working tree — the same
    instinct, a different job.
- **What has to be built:** the tree builder, the stamp, and the pre-push check
  that requires it.
- **Where it would live:** the stamp check is in `.githooks/pre-push`, which is
  **vendored verbatim** — so **AgentSmith**. A repo-local copy would be erased by
  `agentsmith sync` and would not bind CI. Per 0.8: not `scripts/`, not a new
  top-level directory.
- **What OTS can do today, and this plan does:** S5's CI job runs `npm ci` from
  `apps/web/package-lock.json` on a fresh `actions/checkout@v4` — a clean tree,
  not this machine's. That is `environment-parity` for the frontend at the only
  layer OTS owns. It is **not** the invariant: it does not run on a tagless
  one-commit copy and there is no pre-push stamp.
- **Status: `gap — PB-114`.** Blocked on O3. **Do not build a partial version in
  `scripts/`.**

### V · Claims cite their test

- **Independent check:** each CHANGELOG bullet names a test the gate can find;
  checked on hook, CI and sweep; lists mutation-checked one entry at a time.
- **What exists:**
  - `~/.agent-framework/scripts/process_gate.py:168-171, 251-253, 1501-1532` — a
    real CHANGELOG rule, driven by a `changelog` key in the repo's
    `process-gates.json` (`file`, `paths`, `except`). It enforces that **the
    CHANGELOG file changed** when a path requiring it changed
    (`needs_changelog`). It does **not** check that a bullet names a test.
  - **`~/.agent-framework/scripts/mutation_check.py` EXISTS.** Earlier briefings
    said it did not; they were wrong about the framework copy. It is absent from
    *this repo* — `ls scripts/mutation_check.py` → `No such file or directory` —
    because `scripts/` is de-vendored. So the "mutation-checked one entry at a
    time" half **has an implementation**, reachable through the framework install,
    and it refuses to pass on a stale target: its docstring says *"'target absent'
    means the code was refactored and the mutation no longer applies. That is not
    a false alarm — the evidence for that property has expired."*
  - `CHANGELOG.md` does not exist in OTS (`ls CHANGELOG.md` → no such file), and
    `.agenticframework/process-gates.json` declares **no** `changelog` key, so the
    rule is inert here.
- **What has to be built:** (a) a `CHANGELOG.md` and a `changelog` block in
  `process-gates.json` — **gated, and an owner decision**, because it makes every
  future gated commit carry an entry; (b) the bullet-cites-a-test check, which is
  **AgentSmith** work in `process_gate.py`.
- **Where the OTS half would live:** `CHANGELOG.md` (ungated, `**.md`) and
  `.agenticframework/process-gates.json` (gated). **Not `scripts/`.**
- **Unbypassable by:** once declared, `process_gate.py:1501-1532` runs it in the
  `ci` range decision and in `commit`, so `--no-verify` is caught by the
  `pre-commit`/`pre-push` sweep and then by `agentsmith-gates.yml`.
- **What this plan does instead, now:** every slice above names the test that
  would fail if its change were reverted, and the review record's `## Sign-off`
  carries a `Tests added` line
  (`~/.agent-framework/docs/validation-checklist.md` Step 4). That is the claim
  citing its test **by convention**, enforced by a human reading the record — a
  declared gap, not a built control.
- **Status: `gap — PB-114`**, plus an owner decision on whether this repo adopts
  a CHANGELOG at all → [`## Open questions`](#open-questions) Q8.

### Invariants summary

| Invariant | Live in OTS today | After this plan | Blocker |
|---|---|---|---|
| I · Unknown unless certain | behaviour yes (`gate_steps.py`), sweep no | + S4's called-workflow test | O3 for the sweep |
| II · Judge the whole range | one function, three callers — yes | unchanged | O3 for the 11×9 matrix |
| III · Rebuild, don't add | checker yes, **artefact stale** | **closed by S2**, blocking in CI | O3 for the random-sequence check |
| IV · Verify where it will run | **nothing** | + S5's clean-checkout `npm ci` | O3; needs `.githooks/pre-push`, which is vendored |
| V · Claims cite their test | rule exists but undeclared; `mutation_check.py` in the framework only | convention in every review record | O3 + owner decision Q8 |

---

## 3 · What this plan does **not** cover

Each of these is a backlog row, not an omission.

1. **An application and platform inventory (F4 → PB-108).** `apps/web/lib/constants/systems.ts:7-25`
   is 18 hardcoded vendor rows whose own comment (`:3-5`) concedes it *"becomes
   engagement-scoped (consultant-editable) with Postgres"*; a client's own app
   collapses to `{ id: "custom", name: "Custom / in-house" }` (`:23`); and
   `apps/web/lib/types/index.ts:641-659` gives `Initiative` no `replaces` field.
   **L.** Needs a table, a migration and a new router — its own design.
2. **Asset-level teleology verdicts (F5 → PB-109).**
   `teleology-workspace.tsx:406-418` has exactly two row types (stream, and a
   per-function drill-down via `addFunctionRow`), and
   `alignment_router.py:122-155` computes per `(stream, function unit)` only.
   Depends on PB-108. **L.**
3. **Manual initiative authoring (F6 full → PB-110).** `solutions_router.py` has
   no create and no update endpoint. S10 ships the reversibility and the
   confirmation; typing an initiative needs `POST`/`PATCH` `InitiativeRow`, a
   migration and an editable card. **M.** The step-6 design is **silent** on
   manual authoring — see Q3.
4. **Carrying `element_meta` across a BPMN regeneration (F2 full → PB-111).** S11
   contains the damage; the old→new id map spans `process_model_router.py`,
   `process_model_bpmn.py`, `ontology_router.py` and `comments_router.py`, and
   `docs/PRODUCT_ARCHIVE.md`'s PB-022 records the Steps→BPMN write as intended,
   so it is a contract decision. **M.**
5. **Decision rights (review §5.2 → PB-112).**
   `grep -rni "decision right\|decisionRight\|RACI\|accountab" apps/web/{app,components,lib} --include="*.ts" --include="*.tsx"`
   → **0 hits**. `ProcessActor` (`lib/types/index.ts:100-107`) is
   `{id, engagementId, name, kind, functionUnit, description}`. **L.**
6. **Step 7's handoff artefact (PB-105).** Route unbuilt; the only export is
   behind the Settings gear (`settings-governance-workspace.tsx:83`). S12 only
   stops the stepper promising it. See Q5.
7. **Playwright in CI.** S14 repairs the suite and records that **no** gate runs
   it. Adding it needs browsers plus Postgres, Fuseki and Keycloak services in a
   workflow — its own slice, its own design.
8. **Zeroing the 45 type errors and 543 lint errors (PB-113).** S5 ratchets them
   so they cannot grow. Fixing them is 21 files of unrelated work.
9. **The four AgentSmith-side invariants (PB-114).** See [`## 2`](#2--the-five-invariants).
   Blocked on O3.
10. **`providers.json`'s `"version": "^3"` against the installed 4.0.1.** Flagged
    in [`## 2`](#2--the-five-invariants); reconciling it is a gated
    `.agenticframework/**` change and an owner call.
11. **PB-052** (stepper and footer use the first loaded stream, not the stream in
    the URL), **PB-088**, **PB-090**, **PB-091**, **PB-093**. Open, named by the
    review, untouched here.
12. **`ET.fromstring` entity hardening** on consultant-uploaded BPMN
    (`services/api/linear_bpmn.py`, `bpmn_utils.py:49`). The review flags it under
    P11 as outside its UI scope; it stays outside this plan's too, and deserves a
    separate security look.

### Findings dropped, and why

| Finding | Why it is not a slice |
|---|---|
| **F4** | Deferred to **PB-108**. L: new table, migration, router. Needs its own design. |
| **F5** | Deferred to **PB-109**. L, and blocked on PB-108. |
| **F6 (full)** | Split: S10 ships the reversible half and the confirmation; authoring is **PB-110**, and the step-6 design's silence is an owner question (Q3). |
| **F2 (full)** | Split: S11 contains it; the id map is **PB-111**. |
| **F12 (other five wizard reviews)** | **Not dropped** — S14 step 4 re-signs all six Group 5 lines. |
| review §5.2 (decision rights) | Deferred to **PB-112**. L. |

---

## Open questions

Each says which slice it affects, and whether it **blocks**.

1. **Is the Reality screen a wizard step, a tab inside step 3, or an action on
   step 5?** → **Affects S6, does not block it.** Resolved by evidence for now:
   `.agent-rfc/designs/wizard-step5-gap-analysis.md:3-14` lists
   `apps/web/components/reality/**` and `apps/web/app/engagements/[id]/reality/**`
   in **step 5's own scope**, and `:50` treats Reality as step 5's "coupled
   compare" — so S6 links it from the Gap Analysis screen. If the owner wants it
   as step 3.5 or a step-3 tab, S6 is reworked and `WORKFLOW_STEPS` gains an entry.
   **Note for the owner:** the review's proposed fix (render `ObjectivesContextPanel`
   on the step-2/3 sidebars) contradicts two approved designs that deliberately
   removed it — see [`## Corrections to the review`](#corrections-to-the-review).
2. **Is the presenter a step or a mode?** → **Affects S6, does not block it.**
   S6 ships a header `Present` action, justified by
   `workshop-workspace.tsx:650-659` (full-screen chrome, `Exit` to the engagement
   home). If the owner says "wizard step", S6's step 2 is reworked and
   `WORKFLOW_STEPS` + `workflowStepHref` gain a `workshop` case.
3. **Should a consultant be able to write an initiative by hand?**
   `.agent-rfc/designs/wizard-step6-initiatives.md` is silent — it covers
   AI-vs-heuristic sourcing, the two-stream `409` and status writes, and never
   names manual authoring as in scope **or** as deferred. That silence is the
   `backlog-discipline` half of F6. → **Blocks PB-110.** Does **not** block S10.
   If AI-only is deliberate, it must be said in the design **and** on the screen.
   **Answered 2026-12-20 by the owner: build manual authoring and editing** —
   PB-110 is Decided and ready to design.
4. **Does "test every captured app against the teleology" survive without an app
   inventory?** PB-108 and PB-109 are the two L items and they are the journey's
   stated money output. → **Blocks PB-108 and PB-109.** If they are out of scope,
   `README.md` and `docs/SPECS.md` must narrow the claim so the screens stop
   implying a verdict they cannot hold. **No slice here touches those docs** —
   that is an owner call, not an executor's.
   **Answered 2026-12-20 by the owner: in scope** — build PB-108, then PB-109;
   the README/SPECS claim stands.
5. **What does step 7 hand off, and in what format?** PB-105 open, route unbuilt,
   no initiative-portfolio export at all. → **Blocks PB-105.** Does not block S12,
   which only makes the label honest.
   **Answered 2026-12-20 by the owner: both** — a sign-off document pack
   (approved teleology, gaps, initiative portfolio) and a spreadsheet of
   initiatives. PB-105 is Decided and ready to design.
6. **Multi-consultant live editing: in scope for v1?** PB-047 ships participants
   and `consultant-parallel-discovery.spec.ts` exercises parallel work, but every
   write is last-write-wins. → **Affects S15, does not block it.** S15 adds an
   **optional** `updated_at` precondition, which is correct either way. If the
   answer is single-writer, the screen must say so, and that is a further slice.
7. **The step-3 empty-state string.** `.agent-rfc/designs/wizard-step3-data-model-graph.md:46`
   specifies `"Custom process — add business concepts here"`; the build shipped
   `"Custom process — start from this seed concept, or link steps as you grow the
   model."` (`ontology-workspace.tsx:660`). Is the design's wording still wanted
   once the control exists? → **Affects S16's copy only.** S16 proceeds with the
   design's wording, since the design is the approved record.
   **Settled with S16, 2026-12-28:** the design's wording, plus where the control is.
   A stakeholder, who cannot add, reads that a consultant does.
8. **Does this repo adopt a `CHANGELOG.md` and the gate's changelog rule?**
   `process_gate.py` supports it; `process-gates.json` declares no `changelog`
   key; the file does not exist. Declaring it makes **every** future gated commit
   carry an entry. → **Blocks invariant V.** Owner decision; no slice here assumes
   either answer.
9. **`providers.json` pins `"version": "^3"` and `setup-agentsmith@v3.0.0`; the
   installed CLI is 4.0.1.** Intended, or drift? → **Blocks nothing in this plan**
   (the gate answered every probe), but it is a gated `.agenticframework/**` change
   and an owner call.
   **Answered 2026-12-20 by the owner: repin to v4.1.2** — drift, made
   visible when the first push found no `v3.0.0` tag on GitHub. PB-135.

---

## Corrections to the review

Two claims in `docs/UI_REVIEW_2026-12-04.md` were re-checked against the files and
found wrong. Both were acted on in this plan; neither is a reason to distrust the
rest of it, every other citation checked out.

1. **F1's "smallest fix" reverts two approved designs.** It says to *"render
   `ObjectivesContextPanel` on the process and ontology sidebars where the
   step-2/3 designs placed it."* The designs **removed** it:
   `wizard-step2-current-flow.md:33,72,145` (*"Removes premature
   `ObjectivesContextPanel` from Step 2 (objectives belong to Step 4 Target
   State)"*) and `wizard-step3-data-model-graph.md:21,42,97` (*"Remove
   `ObjectivesContextPanel` from Step 3"*, cited as `no-redundant-artifacts`). The
   orphaning F1 reports is **intended**. S6 therefore links Reality from **step
   5**, whose design owns both `components/reality/**` and the
   `[id]/reality/**` route, and **deletes** the orphan.

2. **F11 understates the blast radius.** The review says
   `demo-recording-flow.ts` is *"driven by `demo-script.spec.ts` and
   `consultant-flow.spec.ts`"*. It is imported by **eight** specs.
   `runParallelConsultantDiscovery` — used by
   `consultant-parallel-discovery.spec.ts`, which the review does not list as
   stale — carries the same dead `"Stream teleology"` selector at `:297` and a
   bypassing `page.goto` at `:307`. S14 covers both. The other four specs import
   only `pickOption` / `createEngagementViaUi`, which are clean — so the repair
   must be surgical.

Also recorded, as context the review left out rather than got wrong:

- **`agentsmith gate kg impact`'s empty set is not a defect** (0.3). The set was
  empty because nothing gated was modified; the graph covers 406 `apps/web/**`
  nodes and works once a gated file is staged.
- **Three blockers the review did not reach**, each now a slice:
  `ci-python-fastapi.yml` calls a workflow that does not exist, so **no API CI has
  ever run** (S4); the committed knowledge graph is **stale at HEAD**, so
  `kg check` is red in CI (S2); and `tsc --noEmit` (**45** errors) and
  `npm run lint` (**543** errors) are **both red at HEAD**, which is why S5 ships
  a ratchet rather than a clean gate.
