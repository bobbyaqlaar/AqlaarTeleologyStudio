# Handoff — aqlaar-teleology-studio

**Date:** 2026-12-10
**Branch:** `main`
**HEAD:** this handoff's own commit. The last **code** commit is `a0151c1` —
`fix: give the functions directory its menu group` (PB-122).
**Remote:** local `main` is **73 commits ahead** of `origin/main` at `a0151c1`,
and this file makes 74. **Do not push unless asked.** Measure it, never copy:
`git rev-list --count origin/main..HEAD`.

**Next slice: S15** — `docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md`
§ S15. The design and review records that unlock it are committed; **S15 adds
Pass 14**, and the Sign-off becomes S4–S15.

**Read § 1 below before you plan anything.** Two things changed under this plan
that no earlier handoff describes: endpoints and credentials moved out of source,
and the Playwright suite **runs on this machine now** — it had never run once.

This replaces the 2026-12-07 (`87ff0be`) handoff wholesale.

---

## What landed since `87ff0be`

| Commit | What |
|---|---|
| `afa4de8` | **S14 steps 4+5**, ungated. The six wizard reviews' `Group 5` lines now say which levers were walked; `docs/review-levers.md` says no gate runs e2e |
| `9694019` | **PB-118** — every port and URL comes from `apps/web/config/endpoints.json` |
| `e467320` | **PB-119** — every credential comes from the environment; none in source, image or compose |
| `1af620a` | **S14 steps 1-3** — the e2e journey walks by clicking, not by URL |
| `9232d48` | PB-122's real cause, and a correction: the row's first framing was wrong |
| `a0151c1` | **PB-122** — the functions directory no longer destroys the screen |

---

## 1. Two things that changed under the plan

### 1.1 You need a `.env`, or nothing starts

PB-119 removed every credential default from source. `.env` is gitignored and
**this machine's is already filled**; a fresh clone needs one. `.env.example`
names each required variable with empty placeholders:

```
FUSEKI_USER  FUSEKI_PASSWORD  OTS_DB_USER  OTS_DB_PASSWORD
POSTGRES_USER  POSTGRES_PASSWORD  KEYCLOAK_ADMIN_USER  KEYCLOAK_ADMIN_PASSWORD
OTS_E2E_SSO_PASSWORD_ALEX  OTS_E2E_SSO_PASSWORD_JORDAN
```

Unset, you get a named error, not a default: `docker compose up` fails with the
variable named (`${VAR:?…}`), and the API raises naming it. That is the point.
`services/api/main.py:15` loads `.env` before it imports `db` or
`fuseki_client`, and `services/api/tests/conftest.py` now loads the same file,
so the suite sees what the app sees. CI's step `env:` still wins — `load_dotenv`
does not override.

Endpoints are the other half: `apps/web/config/endpoints.json` is the single
home, read through `apps/web/lib/config/endpoints.ts` and
`services/api/endpoints.py`. **Precedence: a non-empty environment variable,
then the file, then an error naming the key.** No literal fallback survives, and
two sweeps fail if one returns.

**The file sits inside `apps/web/` because it must.** Next resolves no module
outside its project root, which is inferred from the lockfile, and the only
lockfile is `apps/web/package-lock.json`. A repo-root `config/` passed `tsc` and
204 node tests and the app could not boot — the edge bundle died on
`middleware.ts`. `turbopack.root` at the repo root was measured and rejected:
17,797 files into the watch set, a second checkout under `.claude/worktrees`,
305 MB of `services/ingest/cache`. Review record Pass 4 keeps that defect.

### 1.2 Playwright runs now — and port 8001 no longer matters

`track-a-api-1` still holds 8001 and still answers 404. It is irrelevant:
`profiles.e2eAuthRequired.api` is **8002** in the config file, so webServer 3
binds a free port. **Do not stop that container.**

`npx playwright test --project=chromium` from `apps/web`:

| | before S14 | now |
|---|---|---|
| passed | **0** | **4** |
| failed | 8 | 4 |
| skipped | 2 | 2 |

Passing: `consultant-parallel-discovery` (25.5s), `ask-show-and-tell` (19.3s),
`process-actor-method` (9.9s), `seed-promote` (22.2s). Skipped: `sso-login` ×2,
`test.skip(!keycloakAvailable)` — Keycloak is not up (PB-121).

**The four failures are named, and not one is a selector:**

1. `consultant-flow`, `demo-script` — **the LLM has no credit.** The app says it
   plainly: *"Gap bridging failed: … 400 Your credit balance is too low to
   access the Anthropic API."* It reports the failure instead of faking a
   result. Everything after that wall was probed and is sound; the probe was
   restored byte-identical by hash.
2. `reality-scoped-edit` — **the membership gate, working as designed.** Its API
   section expects 200 from a stakeholder PATCH and gets 404.
   `membership.py:3-6,56-61` returns 404 for a non-participant on purpose, "so a
   guessed id is not confirmed". Verified: that engagement's `participants` held
   only `user-consultant`. The spec predates PB-047/PB-048. **Do not weaken the
   assertion** — making it pass means adding a participant through the product.
3. `p0-scope-gates:57` — expects 403 from
   `POST /api/v1/teleology/{id}/rows/{rowId}/status`, gets 404. Route exists
   (`teleology_router.py:371`); `_get_row_or_404` runs before `require_edit_unit`
   (`:381-382`). Pre-existing, almost certainly (2) again.

**The last full-project run predates `a0151c1`.** Since then those four were run
individually and pass. Re-running the whole project is the first thing to do,
and it takes ~6 minutes.

---

## 2. Tests & environment

```bash
cd apps/web && npm test
uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests
```

Authoritative list: `docs/review-levers.md` § **Repo gates**, corrected again by
PB-118, PB-119 and PB-120.

- **Clear TWO directories before reading any web gate:**
  ```bash
  rm -rf apps/web/.next/dev/types apps/web/.next-sso-required
  ```
  The first makes `tsc` read 42 instead of 38 (a `next dev` run generates
  `validator.ts`, which `tsconfig.json` includes). The second makes `eslint`
  read **591** instead of **14** — see PB-120 below.
- **Web suite: 210 pass, 0 fail** (195 at `87ff0be`). `tsx --test lib/**/*.test.ts
  lib/*.test.ts`; `sh` expands `**` one level, so `lib/<dir>/x.test.ts` runs and
  deeper does not. The three new directories — `lib/config/`, `lib/ui/` — are one
  level deep and collected.
- **API suite: 432 passed** with `docker compose up -d postgres fuseki`
  (Postgres **5434**, Fuseki **3030**). It leaves throwaway engagements behind;
  a burst of `engagement.created` rows is the suite, not your browser walk.
- **The three ci-web gates, extracted from the workflow** rather than retyped:
  ```bash
  python3 -c "
  import pathlib,subprocess,yaml
  r=pathlib.Path('.'); d=yaml.safe_load((r/'.github/workflows/ci-web.yml').read_text())
  for s in d['jobs']['web']['steps']:
      if 'run' in s and s['name']!='Install dependencies':
          p=subprocess.run(['bash','-eo','pipefail','-c',s['run']],cwd=r/'apps/web',capture_output=True,text=True)
          print(s['name'],'exit',p.returncode)"
  ```
  At `a0151c1`: `Unit (npm test) exit 0` (210 pass), `Type errors do not increase
  exit 0` (`38 / 38`), `Lint errors do not increase exit 0` (**`14 / 543`**).
- **Ruff: run it PINNED or it lies.** `ruff==0.15.20` (`ci-python-fastapi.yml:73`).
  Green at `a0151c1`: `ruff check .` → `All checks passed!`;
  `ruff format --check .` → `170 files already formatted`. An unpinned `--with
  ruff` resolves 0.16.x and invents errors. If a file needs formatting, format
  **that file by name**.
- **`kg check`: 432 / 178 / 113** at `a0151c1` (423 / 173 / 104 at `87ff0be` —
  five new modules since). It rewrites the fixture on **every** run; `git add`
  new files **before** running it.
- **`next build` still cannot run** — it dies on one of PB-113's 38 errors in a
  file no slice here touches. Not your slice's doing. Not a gate.
- **Dev servers:** `.claude/launch.json` has `api` (8000) and `web` (3001).
  Start api first and wait for `/health` → `{"status":"ok","fuseki":true,
  "postgres":"ok"}`.
- Alembic head `s130a3b4c5d6`. Local AgentSmith **4.0.1**; CI installs
  `setup-agentsmith@v3.0.0`, so a local `rules check` exits 1 — expected.
- **GitHub Actions has still executed nothing on this `main`.** Nothing is
  pushed. No row anywhere may be called CI-green.

---

## 3. Traps, in the order they bite

1. **Commit subject ≤ 72 characters after the type.** The gate refuses longer.
2. **`## Pass N — findings: K` takes the count and nothing else.** A suffix makes
   it parse as no pass at all (`process_gate.py:373`).
3. **Do not split a review record on the FIRST `## Sign-off`.** The string occurs
   twice in `workshop-journey-remediation.md`. Split on the last, or by line.
4. **Check records with the gate, not by eye** — import `process_gate` and call
   `check_review` / `check_design`. Build `known_slugs` with
   `pg.lever_slugs(...)`: pass an empty set and every design "cites no lever".
5. **`git checkout --` cannot restore a mutation to a NEW file.** Copy to the
   scratchpad first and restore by hash.
6. **Do not check scope with `fnmatch`.** Use `pg._any(path, pg.design_scope(text))`.
7. **NEW — `git add <dir>` sweeps in `agentsmith-2-0-upgrade.md`.** It is
   untracked, owner-only, P1 is literal `TODO`. It was committed by accident
   twice this session and removed both times. **Stage by explicit path.**
8. **NEW — one `next dev` per directory.** A dev server started from
   `.claude/launch.json` on 3001 makes Playwright's own webServer fail with
   "Another next dev server is already running". Stop the preview before running
   the suite.
9. **NEW — killing a Playwright run orphans its four servers**, and the one on
   3100 comes back hung (answers nothing, so the next run waits out its 120s
   timeout). Kill the orphans by PID before re-running.
10. **NEW — `.next-sso-required` inflates the lint count by ~577.** Playwright's
    fourth webServer builds it; `eslint.config.mjs:9-15` ignores `.next/**` but
    not it. See PB-120.
11. **Counting is not guarding.** Name the things you mean, one by one, mutate
    each, and **check the mutation actually changed the file** — one this session
    "survived" because the mutation was too weak, not because the test was.
12. **A sweep that reads `lib/` reads its own test file.** Build the needle at
    runtime. Both new sweeps do (`"local" + "host"`, `"DropdownMenu" + "Label"`).
13. **An exemption list rots.** Both PB-118 sweeps carry anti-rot assertions, and
    they are how PB-119 discovered its own exemptions had become lies. Keep that
    shape: exempt by **line**, not by file, and assert each exemption still
    matches.

---

## 4. S15 · what to know before you start

Read § S15 of the plan; it is authoritative. It is the **largest slice here**,
size M, and it is **gated**. Four steps: debounce `handleXmlChange`, stop the
editor remount, add an `updated_at` precondition returning **409**, and confirm
the audit-row volume falls.

Two things the plan's § S15 does not know:

- **`apps/web/e2e/consultant-parallel-discovery.spec.ts` now passes**, and the
  plan cites it as the proof that last-write-wins is reachable. It is a live
  test again, so S15 can use it as evidence rather than as an argument.
- **The audit-volume step (4) is measurable now.** `audit_events` grew 53 rows
  across this session's e2e runs; query `engagement_id` to attribute them.

S15 needs no new design record: `.agent-rfc/designs/workshop-journey-remediation.md`
covers S4–S15 and its seventeen globs include the files § S15 names. **Check
before you edit** — `apps/web/playwright.config.ts` is NOT in them (PB-118 and
PB-119 changed it under their own records).

---

## 5. Open, and owner-only

1. **PB-120** — the eslint ratchet counts generated code. `eslint.config.mjs:9-15`
   ignores `.next/**` but not `.next-sso-required/**`. With it present lint reads
   **591**; cleared, **22 problems: 14 errors, 8 warnings across 11 source
   files**. So the committed `eslint_errors: 543` was measured on a polluted tree
   and is ~39x loose, and **PB-113's headline lint figure describes generated
   code**. The fix is one `globalIgnores` line plus a new baseline — two gated
   files, its own record. **Small, and ready.**
2. **PB-121** — two credential sites PB-119 could not finish honestly.
   **(a)** `.github/workflows/ci-python-fastapi.yml:33-34,46,127-131` holds the
   throwaway CI service credentials; the right source is a repository secret, but
   an unset `${{ secrets.* }}` expands to an empty string and would break a CI
   that has never run. **The owner must create the secrets first.**
   **(b)** `infra/keycloak/ots-realm.json` ships `alex` and `jordan` in
   plaintext; realm import does not interpolate env vars, and :8081 is held by an
   unrelated Python process, so no replacement path could be run.
   Both are pinned by assertions that fail if they silently change.
3. **PB-118, PB-119 and PB-122 landed but their rows still say `Open`.**
   `docs/PRODUCT_BACKLOG.md`'s own governance says a completed item moves to
   `docs/PRODUCT_ARCHIVE.md` with date and evidence. Three moves, five minutes,
   and nobody did it. **Do this first.**
4. **The ontology banner collision**, declared and unfiled.
   `components/ontology/ontology-workspace.tsx` keeps ONE `banner` state
   (`:102`, `:109-119`), so an async "Link draft failed: …" from the drafting
   agent (`:180`) overwrites "Promoted seed for …" (`:389`). It made a spec fail
   while the promote had in fact succeeded. `ambiguous-signals`: one slot holding
   both "your action worked" and "a background job failed". Unowned.
5. **Two id-for-label nits**, declared in S14's Pass 11. `#function-unit`
   (`components/bpmn/function-tag-panel.tsx:134`) shows the unit's id (`sales`)
   where the option was picked by its label (`Sales`), and the thesaurus trigger
   (`components/ontology/thesaurus-panel.tsx:183-185`) shows `apqc` not
   `APQC PCF`. Same family as PB-109. Two e2e assertions match
   case-insensitively because of it, each with a comment saying so.
6. **PB-113** — 38 tsc errors, ratcheted not zeroed; one of them is why
   `next build` cannot run.
7. **The breadcrumb defect** (Pass 3), **the alignment heatmap's unreachable
   rows** (Pass 5), **gated stepper chips with no `aria-disabled`** (Pass 9),
   **the presenter's rail toggles reporting PINNED not ON SCREEN** (Pass 10),
   **`DraftActionCard`'s over-claim** (Pass 7), **an F7 residue in
   `initiative_draft.py:181`** (PB-109), **a private-name import of
   `bpmn_utils._BPMN_NS`** (Pass 8). All declared, none owned.
8. **PB-114** needs an owner decision; four of its five invariants are
   AgentSmith-side. **T-D1** in `governance-enforcement-tenant.md` has no
   approval id — the owner runs `agentsmith approve` at a terminal.
9. **`agentsmith-2-0-upgrade.md`** — untracked, P1 is literal `TODO`. Leave it,
   and see trap 7.

---

## 6. Working tree right now

```
 M .agent-history.log                               # gate's own append; "do not rewrite"
 M .claude/launch.json                              # do NOT commit
?? .agent-rfc/designs/agentsmith-2-0-upgrade.md     # owner-only; see trap 7
```

`.agent-history.log` carries one `stop_gate_blocked` entry from this session,
flagged `hitl_resolved: false`. It was resolved — by writing S14's Pass 11 and
committing — and the file says not to rewrite it, so it was left uncommitted
rather than commit a false unresolved MAJOR. The other two have been untouched
for ten sessions.

**The dev database holds ~534 engagements**, 21 of them from this session's e2e
runs (failing specs skip their own cleanup). `eng-a774560a` and `eng-f27e122e`
are the two with scope and processes loaded; both were re-read after the runs and
are intact. Nothing was deleted.

---

## 7. How to land a slice

1. **Design** — S4–S15 are covered by
   `.agent-rfc/designs/workshop-journey-remediation.md` and its **17** globs.
   Anything outside needs its own record (`agentsmith design new <slug> --scope …`),
   as PB-116, PB-117, PB-118, PB-119 and PB-122 did. Answer **every** pillar in
   the form the gate parses: `- P<n> applies|n/a|gap — <why>`.
2. **Tests that can fail**, then the implementation. Show them red first, mutate
   every assertion, and confirm each mutation changed the file before running it.
3. **Review** — add `## Pass N — findings: K` to the matching review record in
   the **same commit**, and rewrite `## Sign-off` to the cumulative state.
   **S15 is Pass 14**, and the Sign-off becomes S4–S15. Name the
   `apps/web/node_modules/next/dist/docs/` guide you read (next@16.2.9), per
   `apps/web/AGENTS.md`.
4. **Backlog** — check an id exists before citing it. PB-118 through PB-122 were
   all minted this session and all are real.
5. **Knowledge graph** — `bash .githooks/process-gate kg check`; commit the
   fixture if it moved.
6. **One commit**, conventional subject ≤72 after the type, with:
   ```
   Design: .agent-rfc/designs/workshop-journey-remediation.md
   Review: .agent-rfc/reviews/workshop-journey-remediation.md
   ```
   A docs-only or records-only commit (`docs/**`, `.agent-rfc/**`, `**.md`) is
   **not** gated and takes no trailers — `afa4de8` and `9232d48` are this
   session's examples, and so is this file.

Gated globs: `.agenticframework/process-gates.json`. **Not** gated: `**.md`,
`.agent-rfc/**`, `docs/**`, `data/**`.

---

## 8. Hard product constraints (unchanged)

- **PB-052** — process/ontology pass `loadedStream={firstLoadedStream(engagement) ?? streamType}`.
  Do not "fix" the stream tabs.
- **PB-082** — do not flip packs to published. **PB-107** — missing `tenant.id`
  returns `None`; do not make it raise.
- **PB-111 owns the id map.** Do not change `_persist_generated_bpmn`
  (`services/api/process_model_router.py:698-717`) or `_seed_from_tasks` (`:720`).
- **PB-110 owns initiative authoring.** **PB-105 owns the step-7 route** and it is
  still not built. **PB-063 is CLOSED** (`docs/PRODUCT_ARCHIVE.md:179`); do not
  write a second key predicate beside `lib/workshop/key-intent.ts`.
- Unset `ENVIRONMENT` is production for redaction. Production workers:
  Temporal/Celery only. Seed only on a fresh DB (`eng-acme-001`).
- **Do not build:** PB-105, PB-082, PB-043, PB-001.
  **Do not close until actually fixed:** PB-052, PB-065, PB-107, PB-043, PB-082,
  PB-105, PB-001, PB-080. PB-104 stays open as a lock.
