# Review — pb-119-credentials-from-env

Design: `.agent-rfc/designs/pb-119-credentials-from-env.md`

**Files:** `services/api/credentials.py` and
`apps/web/lib/config/credentials.ts` (new, with their tests),
`services/api/db.py`, `services/api/migrations/env.py`,
`services/api/fuseki_client.py`, `services/api/Dockerfile`,
`services/api/tests/postgres_url.py`, `services/api/tests/test_postgres_url.py`,
`services/api/tests/conftest.py`, `services/api/tests/test_endpoints_config.py`,
`apps/web/lib/config/endpoints.test.ts`, `apps/web/playwright.config.ts`,
`apps/web/e2e/sso-login.spec.ts`, `apps/web/e2e/sso-required.spec.ts`,
`apps/web/config/endpoints.json`, `docker-compose.yml`, `.env.example`,
`.agent-rfc/fixtures/knowledge_graph.json`, `docs/OPERATIONS.md`,
`docs/UserManual.md`, `docs/manual-test-script.md`,
`docs/TODO-implementation-plan.md`, and `docs/PRODUCT_BACKLOG.md` (PB-121).

Next.js guide read, per `apps/web/AGENTS.md` (next@16.2.9):
`01-app/02-guides/environment-variables.md` again, this time `:198` — *"By
default, environment variables are only available on the server"* — which is why
the SSO passwords are read in the spec process and never reach a bundle.

## Pass 1 — findings: 3

- `provenance-and-precedence` — OK. One ladder for the DSN, in one function:
  `OTS_DATABASE_URL`, else the configured host, port and database plus
  `OTS_DB_USER` and `OTS_DB_PASSWORD`, else an error. `fuseki_client` has no
  ladder at all now: both values are `required`.
- **finding: three sites the first inventory missed.** `git grep` for a URL
  carrying its own credentials (`://user:pass@`) found more than the Dockerfile
  and compose. The one that matters: `services/api/tests/postgres_url.py:13`
  held `postgresql://ots:ots@localhost:5434/postgres` as `_LOCAL_ADMIN`, and
  **four suites create databases through it** — it is configuration living in
  the test tree, not a fixture. It now composes the URL the same way the app
  does, and `test_postgres_url.py` builds its expectations from the environment
  it sets rather than restating a literal. The other two were documentation that
  people copy: `docs/UserManual.md:36`, `docs/manual-test-script.md:33`,
  `docs/TODO-implementation-plan.md:242` and three lines in
  `docs/OPERATIONS.md` now read `<user>:<password>` — five replacements across
  four files. `docs/PRODUCT_BACKLOG.md:241` keeps its literal on purpose: it is
  a dated review finding (R-04, 2026-09-15) describing the very defect this
  change fixes, and rewriting a record is not the same as fixing code.
- **finding: `db.py` lost its import and the whole suite stopped collecting.**
  Replacing the literal with `database_url()` without adding
  `from credentials import database_url` gave `NameError` in 9 collection
  errors. Caught by running the suite, fixed, and `os` — now unused there — was
  removed because pinned ruff said so.
- **finding: two of my own new assertions were wrong, not the code.** The compose
  check demanded that every key matching `DATABASE_URL` start with `${`, which
  no composed DSN can; it now requires credential KEYS to be whole
  interpolations and separately forbids any VALUE from embedding a credential in
  a URL, which is the other way in. And the tracked-file sweep flagged ten
  Markdown files and its own needle: its scope is now files a process reads —
  Markdown is prose, test files hold fixtures — stated in the failure message,
  with `postgres_url.py` checked by name because it is the exception.
- `environment-parity` — OK. `conftest.py` loads the same gitignored `.env` the
  app loads at `main.py:15`, and `load_dotenv` does not override an existing
  variable, so CI's step `env:` still wins. Verified: the suite reads 432 with
  `.env` supplying what source used to.

## Pass 2 — findings: 2

Re-read after the fixes, with the sweeps and the readers mutated.

- **finding: PB-118's exemptions had become lies, and its own test said so.**
  `test_endpoints_config.py` exempted `db.py` and `migrations/env.py` for the
  DSN they carried, and `endpoints.test.ts` exempted `playwright.config.ts` for
  the same. PB-119 deleted all three lines, so all three exemptions were untrue
  — and the anti-rot assertions written in PB-118 Pass 2 failed, which is how it
  was noticed rather than by memory. The Python entries are gone; on the web
  side the whole `EXEMPT`/`scrub` mechanism is gone, because an exemption map
  with nothing in it is a loop over an empty collection wearing the shape of a
  guard (`test-that-cannot-fail`). That sweep now demands zero literals.
- **finding: `playwright.config.ts` was passing five variables it never needed
  to.** It handed `OTS_DATABASE_URL`, `FUSEKI_URL`, `FUSEKI_DATASET`,
  `FUSEKI_USER` and `FUSEKI_PASSWORD` to its two uvicorn children. The API loads
  `.env` itself before it imports `db` or `fuseki_client`
  (`main.py:15`, verified by reading the import order, since the loader must run
  first) and reads endpoints from the config file, so all five are deletions
  rather than rewrites. What remains is this server's reason to exist
  (`OTS_AUTH_MODE`, the issuer) and two paths relative to the runner's cwd.
- `single-source-of-truth` — OK. Fuseki's container password and the API's
  `FUSEKI_PASSWORD` are now the same variable in compose, so they cannot drift.
  The Dockerfile stops declaring `FUSEKI_URL` and `FUSEKI_DATASET` too, which
  compose already sets.
- `validate-on-the-receiving-side`, P11 — OK. Nothing interpolates a credential
  into a shell string any more: the one place that did was
  `playwright.config.ts`, and it no longer carries one. No log or print names
  `DATABASE_URL`; `grep` confirms it.

## Pass 3 — findings: 0

- `gate-integrity` — measured, not argued: **21 mutations, each confirmed to
  have changed the file before the run and restored afterwards by hash. None
  survived.** They cover both `required` implementations (unset, blank, message),
  both DSN composers, the Fuseki default, the image, four compose shapes, the
  tracked-file sweep, the exemption anti-rot, `postgres_url.py`, both sweeps on
  the web side and the PB-118 port sweep now that it has no exemptions.
  One first attempt (M13) **survived and was wrong**: it removed one of the CI
  workflow's two credential URLs, so the exemption was still true. Re-run with
  both removed, it fails as designed. A mutation that proves nothing is not a
  pass, and it is recorded here rather than counted.
- `test-that-cannot-fail`, `aggregates-name-their-scope` — OK. Each sweep proves
  itself against a runtime-built needle and states what it covered: >200 tracked
  files, >5 compose credential keys, >100 web files, >5 e2e specs. M11 (deleting
  compose's credential keys) fails the `checked >= 5` assertion, so a compose
  file with nothing to check reads as broken rather than clean.
- `declared-vs-enforced`, P12 — OK. After this change no credential literal
  remains in application source, in the image, in compose or in an e2e spec, and
  three tests fail if one returns. `.env` stays gitignored; this session filled
  it locally and committed nothing from it.
- `no-fake-offline-fallback`, P15, P16 — OK. There is no rung below the
  environment. `docker compose up` fails naming the variable
  (`${VAR:?...}`), the API raises naming the variable, and
  `docker compose config` was run to confirm the interpolations resolve rather
  than silently expanding to empty.
- `backlog-discipline` — OK. **PB-121** carries the two sites this change
  deliberately did not touch, each with the condition that unblocks it, and two
  assertions pin them: the CI workflow is an exemption that must stay true, and
  the realm's demo users are asserted by name so changing them without updating
  the row fails the suite.
- `docs-match-behaviour` — OK. `.env.example` now names every required variable
  with empty placeholders, and the five documentation lines that showed a
  copy-pasteable credential read `<user>:<password>`.
- `implemented-not-invoked` — OK where it can be: the API suite's 432 passes
  exercise both Python readers, `docker compose config` resolves compose, and the
  web tests exercise `requiredSecret`. The SSO specs that read the demo
  passwords **cannot run here** — port 8081 is held by an unrelated process —
  so this record claims nothing about them beyond that they no longer contain a
  literal and that the lookup is lazy, inside the test body, so Playwright's
  collection for the `chromium` project is unaffected. That last part is
  verified: `--project=chromium` still collects and runs.
- Group 5 · Intuitive UI — n/a, declared. No screen and no control.
- Group 7 · Auth & session integrity — n/a for session semantics. The Keycloak
  issuer and the demo passwords changed **source**, not meaning; no cookie,
  bearer, precedence or refresh path was touched.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] n/a — no screen and no control; credentials moved, nothing rendered
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — the issuer and the demo passwords changed source, not meaning

Tests added:           services/api/tests/test_credentials_from_env.py (12, one parametrized), apps/web/lib/config/credentials.test.ts (4), plus test_postgres_url.py's new no-credential case
Mutation-checked:      yes — 21 mutations, each confirmed to have changed the file before running and restored by hash after; none survived. One first attempt (M13) survived because the mutation itself was too weak and is recorded in Pass 3, not counted as a pass
Fixtures re-pinned:    yes — .agent-rfc/fixtures/knowledge_graph.json. apps/web/ci-baseline.json unchanged: tsc 38, eslint 14 against a baseline of 543 (PB-120 owns that gap; nothing here lowered the source count)
Gates run:             2026-12-09 on 9694019 + this change, with .next/dev/types and .next-sso-required cleared first. ci-web.yml's three steps extracted from the workflow, all exit 0: Unit 207 pass / 0 fail (204 before), tsc 38 / 38, eslint 14 / 543. API suite 432 passed (421 before). ruff 0.15.20: check clean, format --check 170 files. docker compose config resolves every interpolation from the local .env. Playwright: not re-run for this change beyond confirming chromium still collects — the SSO specs it touches need Keycloak on :8081, which an unrelated process holds (PB-121)
```

## Pass 4 — findings: 0

Scope: PB-105 against this design, by reading the change in `handoff.spec.ts`, `demo-recording-flow.ts`, `test_handoff.py`. The sign-off above is for this design's own work and is not repeated.

None of them holds or reads a credential; they use the demo identity headers.

Run for this pass on 2026-12-30: 16 API test files that guard these designs, 185 passed; ruff 0.15.20 check and format clean; `npm test` 304 passed, `tsc --noEmit` 0. Not checked by CI.
