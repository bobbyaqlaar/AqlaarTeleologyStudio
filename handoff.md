# Handoff — aqlaar-teleology-studio

**Date:** 2026-12-07
**Branch:** `main`
**HEAD:** this handoff's own commit. The last **code** commit is `60daade` —
`fix: give every presenter rail an entry point, and name one icon` (S13).
**Remote:** local `main` is **66 commits ahead** of `origin/main` (`2a84204`) as
of `60daade`, and this file makes 67. **Do not push unless asked.** Measure the
count, never copy it: `git rev-list --count origin/main..HEAD`.

**Next slice: S14** — repair the e2e journey, and stop the six wizard reviews
over-claiming. `docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md`
§ S14. The design and review records that unlock it are committed; **S14 adds
Pass 11**, and the Sign-off becomes S4–S14.

**Read § S14 below before you plan anything.** Its step 1 is "run the chromium
project", and the previous handoff told you that cannot be done here because
Keycloak is stopped. **That reason is wrong.** The real blocker is a port
conflict with another project, it is not Keycloak, and whether S14 is a full
slice or only its step 4 turns on it.

This replaces the 2026-12-07 (`2e22641`) handoff wholesale.

---

## What landed since `2e22641`

| Commit | Slice | What |
|---|---|---|
| `60daade` | **S13** | F16, F17. `railVisibilityClass` and `nextOpenRail` in `apps/web/lib/workshop/rails.ts` hold the presenter's rail rule; the component holds no breakpoint. At most one rail is pinned by hand, a pinned rail is on screen at **every** width, and the rest yield the stage until `2xl`. Three header toggles copy the parking lot's existing control at `:637-646`. `process-model-workspace.tsx:918`'s `X` now reads `aria-label="Remove parameter"`. Two new test files: `apps/web/lib/workshop/rails.test.ts` (four) and `apps/web/lib/a11y/icon-button-labels.test.ts` (two) |

**S13 fixed a sibling the plan does not name — the fifth slice running to have
one.** F16 names only the Ask rail (`xl:block`, hidden below 1280px). The
**agenda rail** had the identical defect one breakpoint lower (`lg:block`, hidden
below 1024px, no entry point). Fixing one would have left the other.

**S13 declined two things the plan asked for, and said so in Pass 10.** Its
`key-handler.test.ts` was not written — step 1 is struck and landed in `b667baa`,
`lib/workshop/key-intent.ts` IS that extraction and `key-intent.test.ts` covers
it. And the "assert the icon-button count is ≥10" floor is impossible: the tree
has **5**. Shipped as `>= 4`, with a second floor on the sweep's own file count
so a broken walk still reads as broken.

**All 25 of S13's mutations were confirmed to CHANGE the file before being run**,
because S12 shipped one that did not. None survived.

---

## Corrections to the previous handoff

1. **"65 commits ahead" is stale.** It is **66** at `60daade`. Measure it.
2. **Numbers have moved.** Web suite **189 → 195**. API suite unchanged at
   **412** — S13 changed no Python. `tsc` **38** and `eslint` **543** unmoved;
   `apps/web/ci-baseline.json` was **not** touched.
3. **`kg check` moved to 423 files / 173 guardrails / 104 edges.** The previous
   handoff predicted "422 / 173 / 103 or similar": the file count is **423** and
   the edge count went to **104**, not 103. Three files added, one edge with
   them. Read the numbers the tool prints; do not carry a prediction forward.
4. **Review record line map moved.** Passes at `:58`, `:162`, `:299`, `:453`,
   `:566`, `:731`, `:907`, `:1048`, `:1165`, `:1278`; the real `## Sign-off`
   heading is now **`:1528`**. Trap 3 still applies with those numbers.
5. **"Playwright cannot run here — `ots-keycloak-1` is stopped" names the wrong
   cause.** Keycloak is irrelevant to the `chromium` project. See § S14.

---

## Working tree right now

```
 M .claude/launch.json                              # do NOT commit
?? .agent-rfc/designs/agentsmith-2-0-upgrade.md     # owner-only, P1 is literal TODO — leave it
```

Nothing else. Both have been left untouched for nine sessions; keep it that way.

---

## Tests & environment

```bash
cd apps/web && npm test
```
```bash
uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests
```

Authoritative list: `docs/review-levers.md` § **Repo gates**, corrected by S3 and
again by S5 — **and now carrying one stale number of its own**, see § S14 step 5.

- **The API suite needs services up:** `docker compose up -d postgres fuseki` —
  Postgres **5434**, Fuseki **3030**. With both up: **412 passed**. Cold, every
  failure is a `psycopg` connection refusal: *service down*, not *code broken*.
  **The suite leaves its throwaway engagements in the dev database** — a burst of
  `engagement.created` rows in `audit_events` dated to your run is the suite, not
  your browser walk. Check the `engagement_id` before you blame yourself.
- **Web suite: 195 pass, 0 fail.** `tsx --test lib/**/*.test.ts lib/*.test.ts` —
  `sh` expands `**` one level, so `lib/<dir>/x.test.ts` runs and anything deeper
  does **not**. S13 created `apps/web/lib/a11y/`, which is one level deep and
  therefore collected.
- **Run the three ci-web gates as CI will** — extract them from the workflow
  rather than retyping, which is how S5–S13 were checked:
  ```bash
  python3 -c "
  import pathlib,subprocess,yaml
  r=pathlib.Path('.'); d=yaml.safe_load((r/'.github/workflows/ci-web.yml').read_text())
  for s in d['jobs']['web']['steps']:
      if 'run' in s and s['name']!='Install dependencies':
          p=subprocess.run(['bash','-eo','pipefail','-c',s['run']],cwd=r/'apps/web',capture_output=True,text=True)
          print(s['name'],'exit',p.returncode)"
  ```
  At `60daade`: `Unit (npm test) exit 0` (195 pass), `Type errors do not
  increase exit 0` (`38 / 38`), `Lint errors do not increase exit 0`
  (`543 / 543`). **Clear `.next/dev/types` first** — trap 11.
- **`next build` CANNOT run on this tree, and ci-web does not ask it to.** It
  type-checks, and dies at `apps/web/app/engagements/[id]/connectors/page.tsx:37`
  — *Type 'string[]' is not assignable to type 'ValueStreamType[]'* — one of
  PB-113's own 38 ratcheted errors, in a file no slice here touches. S13 ran it
  to settle a Tailwind question and had to answer that question on the running
  app instead. Do not treat a failing `next build` as your slice's doing, and do
  not add it to a gate.
- **The ratchet may only fall.** If your slice lowers a count, lower
  `apps/web/ci-baseline.json` in the same commit. Raising it needs an
  owner-approved deviation.
- **Ruff: run it PINNED or it lies.** CI installs `ruff==0.15.20`
  (`ci-python-fastapi.yml:73`). Green at `60daade`:
  ```bash
  uv run --with "ruff==0.15.20" -- ruff check .          # All checks passed!
  uv run --with "ruff==0.15.20" -- ruff format --check . # 166 files already formatted
  ```
  An unpinned `--with ruff` resolves 0.16.x and reports `Found 182 errors` /
  `6 files would be reformatted`. If a file ever needs formatting, format
  **that file by name**; never `ruff format .` across the repo.
- **Dev servers**, when you need to look at a screen: `.claude/launch.json` has
  `api` (port 8000) and `web` (port 3001). Start **api first and wait for
  `/health`** returning `{"status":"ok","fuseki":true,"postgres":"ok"}`. If the
  web server was left running from an earlier session, `preview_start` reports
  `reused` and you may get a stale 500 — reload once the API is healthy, and
  read the console carefully: errors tagged *"from an earlier page load"* are
  that stale server, not your slice.
  **The presenter needs a session with slides**: `/engagements/<id>/workshop`,
  reached from the header's "Present". `eng-a774560a` and `eng-f27e122e` both
  have scope and processes loaded. On `eng-a774560a` the presenter will not start
  until you tick its one sub-process ("No sub-process code · 140 steps") — the
  Start button is disabled with nothing chosen.
- Alembic head `s130a3b4c5d6`.
- Local AgentSmith **4.0.1**; CI installs `setup-agentsmith@v3.0.0`. Local
  `rules check` exits 1 against that mismatch — expected, not a defect.
- **GitHub Actions has still executed nothing on this `main`.** Nothing is
  pushed. No row anywhere may be called CI-green.

---

## Traps, in the order they bite

1. **Commit subject ≤ 72 characters after the type.** The gate refuses longer
   ones outright. **S14's suggested subject is 40** — comfortably inside.
2. **`## Pass N — findings: K` takes the count and nothing else.**
   `process_gate.py:373` anchors the heading; a suffix makes it parse as no pass
   at all.
3. **Do not split the review record on the FIRST `## Sign-off`.** The string
   occurs twice: header prose at `:18-19`, and the real heading, now **`:1528`**.
   Splitting on `text.index("## Sign-off")` truncates the file and **silently
   deletes the earlier passes**. Split by line number, or on the last
   occurrence. S8 did this and had to `git checkout --` the record and redo it.
4. **Check the record with the gate, not by eye:**
   ```python
   import sys, pathlib
   sys.path.insert(0, '/Users/mac/.agent-framework/scripts')
   import process_gate as pg
   root = pathlib.Path('.')
   cfg, _ = pg._worktree_config(root)          # returns (Config, errors)
   reg, _ = cfg.load_registry(pg._worktree_reader(root))
   pg.check_review(pathlib.Path('.agent-rfc/reviews/workshop-journey-remediation.md')
                   .read_text(), reg, cfg.registry_declared)   # [] means clean
   ```
   Trap 3 shows up here as `["records no passes ('## Pass N — findings: K')"]`.
5. **`git checkout --` cannot restore a mutation to a NEW file.** An untracked
   file is not in the index. Copy it to the scratchpad first and copy back.
   S13 did exactly this for its three new files before running 25 mutations.
6. **`kg check` rewrites the fixture on EVERY run, green or stale**, and a
   mutation leaves a bumped mtime behind even after the content is restored. If
   a mutated file is NOT one your commit changes, set its mtime back
   (`touch -d "<the value already in the fixture>"`) before regenerating.
   **`git add` new files BEFORE running `kg check`** — it compares tracked files
   only, so an untracked test file reads as "matches" and then goes stale.
   Current green: **423 / 173 / 104**. S14 adds no source file, so expect those
   three numbers back unchanged, with only `last_modified` values moving.
7. **Every changed gated path must be inside the design's scope globs.** Four
   refusals so far. S14 is clean: `apps/web/e2e/**` is in the design's 17 globs,
   and everything else it touches (`.agent-rfc/**`, `docs/**`) is not gated at
   all. Check with the gate, not by eye (trap 8).
8. **Do not check scope with Python's `fnmatch`.** The gate's own `glob_match`
   escapes everything but `*` and `?`, so `[id]` is **literal**. Import the gate
   and use `pg._any(path, pg.design_scope(text))`.
9. **An allowlist entry that can never match is a lie, not insurance.** S13 was
   offered one by its plan and wrote none, because nothing needed one.
10. **Counting is not guarding, and neither is `includes`.** Three slices have
    shipped an assertion that had to be strengthened: S9 asserted a label that
    was also its dialog title; S10 scoped a "no write" check to a whole JSX
    element and caught the wrong prop; S11 used a count threshold a single
    un-gated control slipped past. **Name the things you mean, one by one, and
    mutate each one.** And **check your mutation actually mutates** — S12's did
    not, once. S13 asserted `after != before` on every one of its 25 before
    running them; do the same.
11. **`tsc` reads 42, not 38, after a dev server has run.** `next dev` generates
    `apps/web/.next/dev/types/validator.ts` and `tsconfig.json` includes
    `.next/dev/types/**/*.ts`. `rm -rf apps/web/.next/dev/types` restores 38;
    `.next/` is gitignored (`apps/web/.gitignore:17`).
12. **`pytest -k <name>` with no match exits 5 and reads as "no tests
    collected".** Read the collected count, not the word "passed".
13. **A sweep that reads `lib/` reads its own test file.** Build the needle at
    runtime rather than exempting the file.
14. **NEW — Playwright starts ALL FOUR `webServer` entries, whichever project
    you select, and a 404 is not "ready".** `playwright.config.ts:38-98` declares
    four servers and the runner brings up every one of them before any test. The
    readiness rule is `statusCode >= 200 && statusCode < 404`
    (`node_modules/playwright-core/lib/coreBundle.js:8217-8225`). So a foreign
    process squatting on one of those ports and answering **404** is worse than
    nothing: Playwright decides the server is absent, launches its own, that one
    cannot bind, and the probe keeps reading the squatter's 404 until the 120s
    timeout aborts the whole run. This is exactly the state the machine is in —
    see § S14.

---

## S14 · what the plan says, and what has moved under it

Read § S14 of the plan; it is authoritative on steps and commit. Seven things to
know first, all verified at `60daade` by opening the files or running the code.

### 1. Playwright is blocked by a PORT CONFLICT, not by Keycloak

The previous handoff said "Playwright cannot run here — `ots-keycloak-1` is
stopped and `sso-required` fails closed". The second half is true and the
conclusion does not follow. `chromium` **`testIgnore`s `sso-required.spec.ts`**
(`playwright.config.ts:29`), and that is the only spec that needs Keycloak.

What actually stops the run, measured:

| Port | Wanted by | Held by | Answers |
|---|---|---|---|
| 3100 | webServer 1 (`npm run dev -- -p 3100`) | **free** | — |
| 8000 | webServer 2 (repo API) | free unless you started it | — |
| **8001** | webServer 3 (repo API, `OTS_AUTH_MODE=required`) | **`track-a-api-1`** — a container from **another project** | `GET /api/v1/engagements` → **404** |
| 3101 | webServer 4 (`npm run dev -- -p 3101`) | **free** | — |
| **8081** | Keycloak, for `sso-required` only | a **Python/aiohttp** process, PID 97733 | `/realms/ots` → **404** |

`ots-keycloak-1` is `Exited (255) 13 days ago`, and 8081 is occupied by something
unrelated, so starting the container would not bind anyway. **None of that
matters for `chromium`.** 8001 does: 404 is outside Playwright's ready range, so
webServer 3 never comes up and the run aborts before the first test (trap 14).

**The repo's own auth-required API is fine without Keycloak.** Verified by
running webServer 3's exact command and env on a spare port 8002:
`GET /api/v1/engagements` → **401**, which **is** inside the ready range. So with
8001 free, the whole stack starts and `--project=chromium` can run.

```bash
lsof -nP -iTCP:8001 -iTCP:8081 -iTCP:3100 -iTCP:3101 -sTCP:LISTEN
docker ps --format '{{.Names}}\t{{.Ports}}' | grep 8001
```

**`track-a-api-1` is not ours. Do not stop it.** It belongs to another project on
this machine. **Ask the owner** before freeing 8001, and say why. If the owner
will not free it, S14 cannot be completed as written: the plan's own instruction
then applies — *"Stop, say so, and leave `demo-recording-flow.ts` untouched — a
repaired selector that nobody ran is `fixture-truth` run backwards. Do the
`.agent-rfc` half (step 4) as its own ungated commit and hold the rest."*

**I did not run Playwright.** This section is ports probed, the config read and
the runner's readiness function read. Confirm by running it once 8001 is free.

### 2. The stale selectors have NOT moved — nothing has touched that file

Every line in the plan's table still reads true at `60daade`:

```
Load baseline                50 56
Loading ontology from Fuseki 87
Stream teleology             102 297
Add goal                     103 104
Save row                     106
Edit process                 138
Continue to teleology        150
Reality ↔ Objectives         154 155 158 309     <- the plan names only :155
Workshop mode                167
Download PDF                 237
View audit trail             241
```

The helper→spec map is unchanged too, re-verified rather than copied:
`runDemoRecordingFlow` → `consultant-flow`, `demo-script`;
`runParallelConsultantDiscovery` → `consultant-parallel-discovery`;
`createEngagementViaUi` → `sso-required`; `pickOption` → `ask-show-and-tell`,
`process-actor-method`, `reality-scoped-edit`, `seed-promote`. **The last two
helpers are clean — do not rewrite what four specs depend on.**

### 3. The replacement strings, read off the source

| Repair | The real string, and where |
|---|---|
| `:87` ontology loading | `loadingMessage="Loading data model…"` — `components/ontology/ontology-workspace.tsx:594` |
| `:155` Step 5 link (S6) | `"Compare against the loaded baseline"` — `components/alignment/alignment-workspace.tsx:300` |
| `:167` presenter entry (S6) | header control at `components/shell/app-header.tsx:91-99`. **Its accessible name is `"Present this engagement"`** (`aria-label`, `:91`), not the visible word `Present` at `:99`. The per-stream link is a different control: `"Present this stream"`, `components/reality/reality-workspace.tsx:242` |
| `:237,:241` exports | `components/engagements/engagement-exports-card.tsx`, rendered **only** by `settings-governance-workspace.tsx:83` |

**Two replacements the plan tells you to look up, that are NOT where it points.**

- `"Load baseline"` as a control **does not exist anywhere**.
  `grep -rn "Load baseline\|loadBaseline" apps/web/components apps/web/app` returns
  exactly one hit: `components/engagements/agent-schedule-panel.tsx:273`, and it
  is the *status text* `"Load baseline first"`, not a button. The plan says to
  read `components/scope/vertical-process-matrix.tsx` and
  `scope-directory-workspace.tsx` for the real names — neither file contains the
  string `baseline` or a single `aria-label`. **Find the affordance before you
  write the selector.**
- The step-4 goal controls are likewise not findable by the obvious grep:
  `components/teleology/teleology-workspace.tsx` has no `"Add goal"`, no
  `"Save row"`, and one placeholder only (`"Function drill-down"`, `:448`).

### 4. The plan's step-3 `page.goto` list is incomplete

It names `ask-show-and-tell.spec.ts:29` and `reality-scoped-edit.spec.ts:52`.
`grep -rn "page.goto" apps/web/e2e/` finds **fourteen**, of which these bypass the
chrome into an engagement sub-route:

```
e2e/lib/demo-recording-flow.ts:307   /engagements/<id>/reality
e2e/reality-scoped-edit.spec.ts:45   /engagements/<id>/teleology
e2e/reality-scoped-edit.spec.ts:52   /engagements/<id>/reality
e2e/seed-promote.spec.ts:26          /engagements/<id>/streams/o2c/ontology
e2e/ask-show-and-tell.spec.ts:29     /engagements/<id>/reality
e2e/sso-required.spec.ts:167         <REQUIRED_WEB>/engagements/<id>/streams
```

The rest go to `/engagements`, the list root, which is a legitimate entry point.
Decide each of the six, and leave a comment where a direct URL is the point.
`sso-required.spec.ts:167` is in the project you cannot run — changing it blind
is the thing step 1 exists to prevent; say what you did with it either way.

### 5. The sixth wizard review is not shaped like the other five

S14 step 4 says "where `Group 5 · Intuitive UI` reads `[x] checked`". Five of the
six do, at a fixed-width table line:

```
.agent-rfc/reviews/wizard-step1-scope-directory.md:24
.agent-rfc/reviews/wizard-step2-current-flow.md:21
.agent-rfc/reviews/wizard-step3-data-model-graph.md:20
.agent-rfc/reviews/wizard-step4-target-state.md:20
.agent-rfc/reviews/wizard-step5-gap-analysis.md:21
```

**`wizard-step6-initiatives.md:20` does not.** Its Group 5 is a prose bullet
(`- Group 5 — code matches StatusBanner, StreamChipBar, WizardFooter, …`), so a
scripted edit keyed on `[x] checked` will silently skip it and you will report
six where you did five. Handle it by hand and say so.

**Do not change any pass's finding count** in those six records — the plan is
explicit, and rewriting history is the opposite of this fix. Add a new dated
pass if you need to record something new.

### 6. The levers doc carries a stale number of its own

S14 step 5 edits `docs/review-levers.md` § Repo gates anyway. While you are in
there: **`:122` still says `` `tsc_errors` 45 `` and "they print `45 / 45`"**.
The committed baseline has been **38** since PB-117 (`apps/web/ci-baseline.json`,
lowered 2026-12-05). `:120`'s E2E row should also stop implying Keycloak is why
nothing runs — see § 1 above — and step 5's own instruction is to say plainly
that **no gate runs the e2e suite today**; it is local-only.

### 7. Scope

| Path | |
|---|---|
| `apps/web/e2e/lib/demo-recording-flow.ts` | **IN** (`apps/web/e2e/**`) |
| `apps/web/e2e/*.spec.ts` | **IN** |
| `apps/web/playwright.config.ts` | **OUT** — if you need to touch it, STOP and say so |
| `.agent-rfc/reviews/wizard-step*.md` | not gated |
| `docs/review-levers.md` | not gated |

`apps/web/playwright.config.ts` is **not** inside the design's 17 globs
(`apps/web/e2e/**` does not cover it, and there is no `apps/web/*.ts` glob).
Checked with `pg._any(path, pg.design_scope(text))`, not `fnmatch`. S14 as
written does not need to edit it. If your repair does, that is the fifth
out-of-scope moment in this plan, and every previous one was correctly answered
with a separate record, not a wider glob.

**One commit**, as the plan says: the gated `e2e/**` repairs, the six wizard
records, the levers-doc edit, `## Pass 11 — findings: K`, the rewritten Sign-off,
and the KG fixture if `kg check` moved it. Trailers are harmless on ungated
files; splitting would put the review-record edits in a commit that does not
carry the code they vouch for.

---

## How to land a slice

1. **Design** — S4–S15 are covered by
   `.agent-rfc/designs/workshop-journey-remediation.md` and its **17** globs.
   Anything outside them needs its own record
   (`agentsmith design new <slug> --scope …`), as PB-116 and PB-117 did. Answer
   **every** pillar in the form the gate parses: `- P<n> applies|n/a|gap — <why>`.
2. **Tests that can fail**, then the implementation. Show them red first, and
   mutate every assertion — not a sample of them (trap 10) — checking each
   mutation actually changed the file before you run it.
3. **Review** — add `## Pass N — findings: K` to
   `.agent-rfc/reviews/workshop-journey-remediation.md` in the **same commit**,
   and rewrite `## Sign-off` to the cumulative state. **S14 is Pass 11**, and the
   Sign-off becomes S4–S14. Name the `apps/web/node_modules/next/dist/docs/`
   guide you read (next@16.2.9), per `apps/web/AGENTS.md`, or say why none was
   needed. S13 read `01-app/01-getting-started/11-css.md`; S12 read
   `01-app/01-getting-started/05-server-and-client-components.md`.
4. **Backlog** — check an id exists before citing it. F11 and F12 are S14's own
   findings and carry no PB row; **PB-114** holds the framework-side residue.
5. **Knowledge graph** — `bash .githooks/process-gate kg check`; commit the
   fixture if it moved, after reading trap 6.
6. **One commit**, conventional subject ≤72 after the type, with:
   ```
   Design: .agent-rfc/designs/workshop-journey-remediation.md
   Review: .agent-rfc/reviews/workshop-journey-remediation.md
   ```

**On the trailer rule, corrected in `895b3f8`.** `process_gate.py:417` is
`def trailer(...)` returning `found[-1]` — the **last** match. A second
`Design:` trailer is not refused, it is silently ignored. CI walks
`rev-list --reverse --no-merges base..head` (`:1209`), so a **merge commit is
skipped, not rejected**. Both are reasons to keep one slice per commit and not
to merge, but neither is a gate that stops you.

A docs-only follow-up (`docs/**`, `**.md`) is **not** gated and takes no
trailers; `cea162f`, `895b3f8`, `8055bab`, `5d4b178`, `3222ca7` and `2e22641`
are the examples, and so is this file.

Gated globs: `.agenticframework/process-gates.json`. **Not** gated: `**.md`,
`.agent-rfc/**`, `docs/**`, `data/**`.

---

## Open, and owner-only

1. **PB-113** — 38 tsc errors and 543 eslint errors remain, ratcheted not zeroed.
   One of them is why `next build` cannot run at all.
2. **Port 8001 is held by `track-a-api-1`, another project's container**, and
   port 8081 by an unrelated Python process. Both are owner decisions. Freeing
   8001 is what unblocks S14's step 1; 8081 only matters for `sso-required`.
3. **A breadcrumb defect, noticed and deliberately unfiled** (Pass 3): on Gap
   Analysis the trail reads `Engagements › Zeta › Scope & Directory › Target
   State` while the heading and stepper both say **Gap Analysis**. No slice owns
   it; mint an id only if you intend to fix it.
4. **The alignment heatmap's rows are not keyboard-reachable** (Pass 5). Each
   scope row is a `<tr>` with `cursor-pointer` and an `onClick`, no `tabIndex`,
   no `role`. Pre-existing, unfiled, owned by no slice. **S13 was the keyboard
   slice and deliberately did not widen to it** — the heatmap is
   `alignment-workspace`, not the presenter.
5. **Gated stepper chips carry no `aria-disabled`** (Pass 9). Steps 2–7 render
   as `<div>`s, so a screen-reader user is told nothing about why step 7 is
   absent.
6. **The presenter's rail toggles report PINNED, not ON SCREEN** (Pass 10). At
   1440px with nothing pinned both side rails are visible while both toggles
   read `aria-pressed="false"`. Making it truthful needs the viewport measured
   in JS, which S13 did not add. Declared, not filed.
7. **`DraftActionCard` over-claims and carries an unasserted hue** (Pass 7).
   Out of every current slice's scope. Unowned.
8. **An F7 residue in data, not copy** (Pass 7): `Alignment 0/100`, built at
   `services/api/initiative_draft.py:181`. Carried on PB-109's row.
9. **A private-name import across a scope boundary** (Pass 8): S11's guard reads
   `bpmn_utils._BPMN_NS`. Declared, not hidden.
10. **PB-114** needs an owner decision; four of its five invariants are
    AgentSmith-side and paused by the 2026-09-17 decision at
    `governance-enforcement-tenant.md:20`.
11. **T-D1** in `governance-enforcement-tenant.md` has no approval id. Owner runs
    `agentsmith approve` at a terminal. An agent shell cannot.
12. **`agentsmith-2-0-upgrade.md`** — untracked, P1 is literal `TODO`. Leave it.
13. **PB-109** stays Open, blocked on PB-108. **PB-061** stays Open for the
    mandatory rejection reason. **PB-105** stays Open — the `/handoff` route is
    still not built, and its row carries the three exact strings S12 renamed.
14. **PB-093** stays Open — projector-safe theme and large type. S13's F16 was
    reachability, not theme; one does not close the other.

## Hard product constraints (unchanged)

- **PB-052** — process/ontology pass `loadedStream={firstLoadedStream(engagement) ?? streamType}`.
  Do not "fix" the stream tabs.
- **PB-082** — do not flip packs to published. **PB-107** — missing `tenant.id`
  returns `None`; do not make it raise.
- **PB-111 owns the id map.** Do not change `_persist_generated_bpmn`
  (`services/api/process_model_router.py:698-717`) or `_seed_from_tasks`
  (`:720`). S11 is containment only.
- **PB-110 owns initiative authoring.** S10 closed the reversible half only.
- **PB-105 owns the step-7 route.** S12 renamed and gated; it built nothing.
- **PB-063 is CLOSED and archived** at `docs/PRODUCT_ARCHIVE.md:179`. Do not
  reopen it, and do not write a second key predicate beside
  `lib/workshop/key-intent.ts`. S13 verified it and changed nothing.
- Unset `ENVIRONMENT` is production for redaction. Production workers:
  Temporal/Celery only. Seed only on a fresh DB (`eng-acme-001`).
- **Do not build:** PB-105, PB-082, PB-043, PB-001.
  **Do not close until actually fixed:** PB-052, PB-065, PB-107, PB-043,
  PB-082, PB-105, PB-001, PB-080. PB-104 stays open as a lock.
