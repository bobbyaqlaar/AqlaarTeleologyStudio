# Review — pb-118-endpoints-config

Design: `.agent-rfc/designs/pb-118-endpoints-config.md`

**Files:** `apps/web/config/endpoints.json` (new), `apps/web/lib/config/endpoints.ts` and
its test (new), `services/api/endpoints.py` and
`services/api/tests/test_endpoints_config.py` (new), `apps/web/playwright.config.ts`,
`apps/web/e2e/lib/keycloak.ts`, `apps/web/e2e/lib/demo-recording-flow.ts`,
`apps/web/e2e/p0-scope-gates.spec.ts`, `apps/web/e2e/reality-scoped-edit.spec.ts`,
`apps/web/lib/api/backend.ts`, `apps/web/lib/mock/process-store.ts`,
`apps/web/lib/auth/oidc.ts`, `apps/web/lib/auth/token-cookies.ts`,
`apps/web/app/api/auth/token/route.ts`, `services/api/fuseki_client.py`,
`.agent-rfc/fixtures/knowledge_graph.json`, and the docs the port move made
stale (`docs/OPERATIONS.md:352`, `docs/SPECS.md:389`, `docs/review-levers.md:120`,
`docs/PRODUCT_BACKLOG.md` rows PB-118 and PB-119).

Next.js guide read, per `apps/web/AGENTS.md` (next@16.2.9):
`01-app/02-guides/environment-variables.md`. Its `:182` — *"dynamic lookups will
not be inlined"* — is why there are two helpers rather than one: see Pass 1.

## Pass 1 — findings: 2

- `provenance-and-precedence` — OK. Env, then file, then raise, stated in the
  design before the code and implemented once per language
  (`endpointOr` / `endpoint_from_env_or`). No call site re-derives it.
- `one-catalog`, `single-source-of-truth` — OK. Eleven call sites across two
  languages now read one file. Postgres is deliberately absent from it: nothing
  would read the entry, and `declared-vs-enforced` calls an unread control a
  comment with a name.
- **finding: a browser-side override would have silently stopped working.**
  The first draft had every call site use `endpointFromEnvOr("NEXT_PUBLIC_…", key)`,
  which reads `process.env[name]`. Next inlines only a literal member access
  (`01-app/02-guides/environment-variables.md:182`), so in the client bundle the
  dynamic lookup is `undefined` and the file value would always win — the
  override would be dead without anything failing. Fixed by splitting the
  helper: `endpointOr(fromEnv, key)` takes a value the caller read as a literal,
  and the five browser-visible sites use it; `endpointFromEnvOr(name, key)`
  remains for Node-only callers and delegates to it, so precedence still lives
  in one place.
- **finding: `portOf`'s range check could not fail.** Every URL in
  `apps/web/config/endpoints.json` carries a valid port and a non-URL throws earlier at
  `new URL`, so mutating `if (raw === "" || !Number.isInteger(port) || …)` to
  `if (false)` left the suite green — a guard with no reachable failure path is
  decoration (`gate-integrity`). Fixed by exporting `portFromUrl(value, label)`,
  which `portOf` delegates to, and asserting the branch directly on `:0`, on a
  URL with no port, and on a non-URL.
- `validate-on-the-receiving-side` — OK, and this is why the check matters: the
  port is interpolated into a shell command string for uvicorn and `next dev`,
  so it is validated where it is read, not where it is written.
- `minimal-host-dependency`, P2 — OK. No package added: `json` is stdlib,
  Node imports JSON natively. The cross-root import
  (`apps/web/lib/config/endpoints.ts` → the JSON) was the risk worth measuring;
  `tsc` stayed at **38 / 38**. Pass 4 shows that measurement was not enough.

## Pass 2 — findings: 2

Re-read after the two fixes, with the sweeps mutated rather than eyeballed.

- **finding: the no-literal sweep exempted a whole FILE.** `playwright.config.ts`
  keeps two credential-bearing `OTS_DATABASE_URL` lines (PB-119), and the first
  draft listed the file in `EXEMPT`. Mutation M12 — putting
  `baseURL: "http://localhost:3100"` back — left the suite **green**, because the
  file was already an expected offender. Any future literal anywhere in it would
  have been invisible. Fixed: exemptions are per LINE. `scrub()` drops only the
  exempted lines, the sweep then demands **zero** offenders, and the same change
  went into the Python sweep, whose `db.py`, `migrations/env.py` and `auth.py`
  entries had the identical hole (`grep-for-siblings`: the defect was in both
  languages, not just the one I found it in).
- **finding: the line pattern was too loose.** With `line: /OTS_DATABASE_URL/`,
  a literal could still hide on any line that merely mentioned the variable —
  mutation M25 proved it, and M26 proved the same on `auth.py`. Both patterns now
  match the whole value (`OTS_DATABASE_URL: "postgresql+psycopg://…"`, and
  `auth.py`'s exact docstring phrase), so a comment that name-drops the variable
  is not a free pass.
- `test-that-cannot-fail`, `aggregates-name-their-scope` — OK. Each sweep
  asserts a runtime-built needle IS matched, and asserts its own walked-file
  count (>100 web files, >30 API files), so a sweep that collected nothing reads
  as broken rather than clean. The needles are assembled at runtime
  (`"local" + "host"`), so neither test file exempts itself.
- `pin-unremovable-duplicates` — OK. `docker-compose.yml` keeps its own
  published ports as the deployment descriptor, and
  `test_compose_publishes_the_ports_the_config_file_names` **parses** the YAML
  rather than comparing strings; mutation M21 (publishing 3031) is caught.
- `fixture-truth` — OK. The assertions are positive: a configured value equals
  what the file says, a parsed port equals a number, a planted violation is
  caught. Nothing is proved by the absence of a string alone.

## Pass 3 — findings: 0

- `gate-integrity` — OK, measured rather than argued: **29 mutations, every one
  confirmed to have changed the file before the run, every one restored
  afterwards and re-hashed. None survived.** They cover each configured value,
  each loader branch in both languages, a reverted fix at four call sites, both
  sweeps, both exemption mechanisms, and the compose drift test. The two
  deliberate controls (M25/M26 before the tightening, M27 after) are recorded
  above as findings, not as passes.
- `declared-vs-enforced` — OK. The owner's rule is now enforced by two tests
  that fail on a new literal, not by this document. A new hardcoded endpoint in
  `apps/web/{app,lib,components,e2e}`, in `playwright.config.ts` or in
  `services/api` fails `npm test` or the API suite.
- `no-redundant-artifacts` — OK. The five `?? "http://localhost:…"` fallbacks
  are gone, not shadowed; `os` is still used in `fuseki_client.py` (the Fuseki
  credentials and the data dirs), which pinned ruff confirms.
- `environment-parity` — OK. One file with named profiles, read the same way in
  dev, e2e and CI. No `ENVIRONMENT` branch was added.
- `docs-match-behaviour` — OK. The port move from 8001 to 8002 made three
  statements stale and all three are in this commit;
  `grep -rn 8001 docs/*.md` now returns only the PB-118 row that explains it.
- `backlog-discipline` — OK. PB-118 and PB-119 are real rows added in this
  commit, each with its evidence measured on `afa4de8`, and PB-119 names PB-118
  as its trigger. PB-106 is cited so nobody builds a third settings ladder.
- `implemented-not-invoked` — OK. The TS loader is called by
  `playwright.config.ts`, by `e2e/lib/keycloak.ts` (which four specs import), by
  the four e2e specs and by five app modules; the Python loader by
  `fuseki_client.py`, which `main:app` imports at startup. The API suite's 421
  passes exercise the Python path with no `FUSEKI_URL` override set.
- `ambiguous-signals`, P15 — OK. A missing key raises and names the key; it
  never returns `""` or a localhost default. Mutations M5 and M15 (returning
  `""` instead of raising) are both caught.
- `when-the-fallback-fails`, P16 — OK. There is no third rung: an unreadable or
  invalid file raises, so the API fails to start and Playwright fails its config
  load rather than probing a port nobody chose.
- Group 5 · Intuitive UI — n/a, declared rather than skipped. This change has no
  screen and no control: it moves values the app already used. The three levers
  `~/.agent-framework/docs/validation-checklist.md` Step 2.4 names as unwalkable
  here are not claimed.
- Group 7 · Auth & session integrity — n/a for session semantics. The Keycloak
  issuer's *source* moved; no cookie, bearer, channel precedence or refresh path
  was touched, and `ots-web` (the public client id) was left as a literal because
  it is an identifier, not an endpoint.

## Pass 4 — findings: 1

The first `npx playwright test --project=chromium` run of the change — the thing
this change exists to make possible.

- **finding: the app could not boot. `tsc` and 204 node tests passed over an
  import the running app cannot resolve.** With the file at the repo root,
  `apps/web/lib/config/endpoints.ts` imported `../../../../config/endpoints.json`.
  Next resolves no module outside its project root — inferred from the lockfile,
  and this repo's only lockfile is `apps/web/package-lock.json`
  (`turbopack.md`: *"Files outside of the project root are not resolved"*). The
  **edge** bundle therefore failed on `middleware.ts` → `lib/auth/token-cookies.ts`
  with `Cannot find module '../../../../config/endpoints.json'`, every webServer
  stayed down, and the run died on `Timed out waiting 120000ms from
  config.webServer`. `implemented-not-invoked` is the lever: Pass 3 verified the
  callers by import graph and by node-run tests, and claimed the loader was
  invoked. Neither reads the edge bundle, which is where it broke.
- Fixed by moving the one file to `apps/web/config/endpoints.json`, inside the
  Next project root and inside this design's existing `apps/web/lib/config/**`
  sibling. The alternative — `turbopack.root` at the repo root, which the same
  doc offers — was measured and rejected: **17,797** files would enter the watch
  set, including a second checkout under `.claude/worktrees` and 305 MB of
  `services/ingest/cache`. No second home was created and no drift test was
  needed; the Python loader reads the same file by path.
- This is recorded rather than amended away: the defect was found by running the
  thing, after three passes of reading had called the change clean.

## Pass 5 — findings: 0

- `implemented-not-invoked` — OK, now measured where it runs. All four
  webServers start, the edge bundle resolves the import, and a chromium spec
  executes. `rm -rf apps/web/.next/dev` first, so the stale failed bundle is not
  what gets read.
- `gate-integrity` — OK. The 29 mutations were re-run after the move; the suites
  behave identically, since only the import specifier and the Python path
  changed.
- `docs-match-behaviour` — OK. Every mention of the file's location moved with
  it: the design, this record, both loaders, both test messages,
  `playwright.config.ts`'s comment, `docs/OPERATIONS.md:352`,
  `docs/SPECS.md:389`, `docs/review-levers.md:120` and the PB-118 row.
- **One e2e failure remains, and it is not this change's.**
  `e2e/p0-scope-gates.spec.ts:57` expects 403 from
  `POST /api/v1/teleology/{id}/rows/{rowId}/status` and gets **404**. Measured,
  not assumed: the route exists (`services/api/teleology_router.py:371`),
  `_get_row_or_404` runs before `require_edit_unit` (`:381-382`) so a 404 is a
  lookup miss rather than a scope denial, and `TeleologyRowModel.id` carries no
  alias (`:55`) so the spec reads a real id. The same test's earlier calls
  through `${API}` succeeded, so the endpoint resolves. The cause is not
  established and is **not** guessed at here: it is exactly what plan S14 step 1
  exists to find, and it belongs to F11, not to PB-118.

## Pass 6 — findings: 1

Re-running the gates after Pass 4's move, against the state the e2e run left.

- **finding: my own Pass 3 and Pass 5 gate readings were taken on a polluted
  tree, and the repo's lint ratchet is built on the same pollution.** The
  `Lint errors do not increase` step came back **exit 1, 591 vs baseline 543** —
  a rise of 48 — and not one of the 48 was in code this change touched. They are
  in `.next-sso-required/`, the dist dir Playwright's fourth webServer builds
  (`OTS_NEXT_DIST_DIR`), which `eslint.config.mjs:9-15` does not ignore although
  it ignores `.next/**`. 169 of the errors sit in a single `next-devtools`
  chunk. `rm -rf apps/web/.next-sso-required` and the same command reports
  **22 problems: 14 errors, 8 warnings across 11 source files**, exit 0.
- So the committed `eslint_errors: 543` was itself measured on a tree carrying a
  stale copy of that directory — from a session that ran Playwright before the
  port conflict — and the ratchet is roughly 39x looser than the code it guards.
  CI has been passing it trivially, and **PB-113**'s headline "543 eslint
  errors" describes generated code rather than this app.
- Not fixed here, and not quietly: the fix is one `globalIgnores` line in
  `apps/web/eslint.config.mjs` plus a new `apps/web/ci-baseline.json` value,
  both gated and both outside this design's scope globs. Filed as **PB-120**
  with the measurements, and `docs/review-levers.md` § Repo gates now tells the
  next session to clear `.next-sso-required` as well as `.next/dev/types`
  before reading either gate. This change's own commit leaves the baseline at
  543: nothing in it lowered the source count, so there is nothing of its own
  to ratchet.
- `run-the-gates-ci-lists` is the lever, applied to my own reading: the state I
  measured was not the state CI sees, and the difference ran in my favour.

## Pass 7 — findings: 0

- The three ci-web steps, re-run with `.next/dev/types` and
  `.next-sso-required` cleared, as `docs/review-levers.md` now instructs: Unit
  **204 pass / 0 fail**, `tsc` **38 / 38**, `eslint` **14 / 543**, all exit 0.
- API suite **421 passed**. `ruff==0.15.20` check clean, `format --check` 168
  files. Nothing in this change touches Python behaviour beyond
  `fuseki_client.py`'s two constants.
- `aggregates-name-their-scope`, applied to this record: every number above
  states the tree it was measured on, because two of them changed meaning when
  the tree did.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] n/a — no screen and no control; values moved, nothing rendered
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — the issuer's source moved; no cookie, bearer or session change

Tests added:           apps/web/lib/config/endpoints.test.ts (9), services/api/tests/test_endpoints_config.py (9, three parametrized)
Mutation-checked:      yes — 29 mutations, each confirmed to have changed the file before running and restored after; none survived. Two of them (M12, M25) found real holes in the sweeps, recorded as Pass 2's findings
Fixtures re-pinned:    yes — .agent-rfc/fixtures/knowledge_graph.json, 423/173/104 -> 427/176/110, three new source files and the design record. apps/web/ci-baseline.json unchanged: tsc 38, eslint 543, neither fell
Gates run:             2026-12-09 on afa4de8 + this change. ci-web.yml's three steps extracted from the workflow, all exit 0: Unit 204 pass / 0 fail (195 before), tsc 38 / 38, eslint 543 / 543, .next/dev/types cleared first. API suite 421 passed (412 before). ruff 0.15.20: check clean, format --check 168 files. kg check green. The lint figure is 14, not the familiar 543: see Pass 6 and PB-120 — the gates above were re-read with `.next-sso-required` cleared. Playwright: `--project=chromium e2e/p0-scope-gates.spec.ts` RAN — all four webServers came up on the configured ports, which is what this change was for and what Pass 4 found broken. One assertion fails (`:57`, 403 expected, 404 received) and Pass 5 names it as F11's, with the evidence that it is not the endpoint change. The full chromium project is NOT yet run: that is plan S14 step 1
```

## Pass 8 — findings: 0

Scope: PB-105 against this design, by reading the change in `handoff.spec.ts`, `demo-recording-flow.ts`, `test_handoff.py`. The sign-off above is for this design's own work and is not repeated.

The spec takes its address from `endpoint("profiles.e2e.api")`. No host or port is written in any of the three.

Run for this pass on 2026-12-30: 16 API test files that guard these designs, 185 passed; ruff 0.15.20 check and format clean; `npm test` 304 passed, `tsc --noEmit` 0. Not checked by CI.
