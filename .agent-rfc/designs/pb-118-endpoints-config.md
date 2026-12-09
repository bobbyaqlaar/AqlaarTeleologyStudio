---
status: active
scope:
  - apps/web/config/endpoints.json
  - apps/web/playwright.config.ts
  - apps/web/e2e/**
  - apps/web/lib/config/**
  - apps/web/lib/api/backend.ts
  - apps/web/lib/mock/process-store.ts
  - apps/web/lib/auth/oidc.ts
  - apps/web/lib/auth/token-cookies.ts
  - apps/web/app/api/auth/token/route.ts
  - services/api/endpoints.py
  - services/api/fuseki_client.py
  - services/api/tests/**
---
# PB-118 — endpoints come from a config file, not from source

## Problem

Ports and URLs are literals in source. Owner rule, 2026-12-09: no port or URL
may be hardcoded — they belong in a config file (YAML / JSON / XML). No app
config home exists: `.agenticframework/tenant.yaml` declares tenant identity and
`.env` holds instance facts; neither holds endpoints.

Measured on `afa4de8` (full list on **PB-118**'s backlog row):

- `apps/web/playwright.config.ts:23,41,54,61,70,76` — 3100, 3030, 8000, 8001.
- `apps/web/e2e/lib/keycloak.ts:3,5,6` — 8081 issuer, 8001 `REQUIRED_API`,
  3101 `REQUIRED_WEB`.
- `apps/web/e2e/p0-scope-gates.spec.ts:10`,
  `apps/web/e2e/reality-scoped-edit.spec.ts:64,76,92,108`,
  `apps/web/e2e/lib/demo-recording-flow.ts:248,323` — literal
  `http://localhost:8000`.
- `apps/web/lib/api/backend.ts:13`, `apps/web/lib/mock/process-store.ts:76`,
  `apps/web/lib/auth/oidc.ts:10`, `apps/web/lib/auth/token-cookies.ts:59`,
  `apps/web/app/api/auth/token/route.ts:7` — an env var with a hardcoded
  fallback, which is a literal that only shows itself when the variable is unset.
- `services/api/fuseki_client.py:10` — `FUSEKI_URL` default
  `http://localhost:3030`.

What it costs today: port **8001** is held by `track-a-api-1`, a container
belonging to another project on this machine, which answers
`GET /api/v1/engagements` with 404. Playwright brings up all four `webServer`
entries whichever project is selected (`playwright.config.ts:38-98`), its
readiness rule is `statusCode >= 200 && statusCode < 404`
(`playwright-core/lib/coreBundle.js:8224`), so the 404 reads as *absent*, its own
uvicorn cannot bind, and the run aborts on the 120s timeout before the first
test. The port is ours to choose and there is nowhere to choose it.

## Approach

One new config file, two small loaders, no new abstraction.

**`apps/web/config/endpoints.json`** is the single home for every endpoint that
code reads. **Inside the Next project root, not at the repo root**, and that is
forced rather than chosen: Next resolves no module outside its project root
(`node_modules/next/dist/docs/01-app/03-api-reference/05-config/01-next-config-js/turbopack.md`,
*"Files outside of the project root are not resolved"*), that root is inferred
from the lockfile and this repo's only lockfile is `apps/web/package-lock.json`.
A repo-root file was tried first and the **edge** bundle could not load it, so
middleware failed and no dev server came up. The documented escape —
`turbopack.root` pointed at the repo root — was measured and rejected: it would
expand filesystem watching to **17,797** files, including a second checkout
under `.claude/worktrees` and 305 MB of `services/ingest/cache`. The API reads
the same one file by path; one home, placed where the stricter runtime can see
it. JSON because Node imports it and Python's `json` is stdlib —
neither side gains a dependency (YAML would add a parser to `apps/web`). Shape:
`services` (fuseki url + dataset, keycloak issuer) and `profiles`
(`dev`, `e2e`, `e2eAuthRequired`, each `web` + `api`).

**Precedence, decided here and not emergent** (`provenance-and-precedence`):

1. The environment variable, when set and non-empty — deployment's override.
2. `apps/web/config/endpoints.json`, for the named key.
3. Nothing. A missing file or key **raises**, naming the key. There is no third
   rung and no literal fallback, so an unset variable can no longer silently
   select a developer's machine.

**`apps/web/lib/config/endpoints.ts`** imports the JSON and exports typed
getters; an unknown profile throws. **`services/api/endpoints.py`** resolves the
file from the repo root relative to `__file__`, applies the same precedence, and
raises `RuntimeError` naming the key. Call sites: `playwright.config.ts`,
`e2e/lib/keycloak.ts`, the four e2e specs with literal API URLs, the five web
runtime fallbacks, and `fuseki_client.py`.

**The auth-required API port moves 8001 → 8002** (measured free on 2026-12-09)
in the config file alone, which is the point: it unblocks
`npx playwright test --project=chromium` without a code edit next time.

**`docker-compose.yml` is not edited.** It is itself a config file and the
deployment descriptor for the containers; its published ports are not source
literals. But it and `apps/web/config/endpoints.json` then name 3030 and 8081 twice, and
`pin-unremovable-duplicates` says an unremovable duplicate ships with a drift
test that **parses** the other side: `services/api/tests/test_endpoints_config.py`
loads the compose YAML and asserts its published Fuseki and Keycloak ports match
the config. Postgres stays out of `apps/web/config/endpoints.json` entirely — nothing
would read it, and a control nothing enforces is a comment with a name.

**Docs made stale by the port move, updated in the same commit** (ungated, so
they carry no gate obligation of their own): `docs/OPERATIONS.md:352`,
`docs/SPECS.md:389`, `docs/review-levers.md:120`.

**Deliberately not in this change**, and why: `OTS_DATABASE_URL`
(`services/api/db.py:34`, `services/api/migrations/env.py:29`,
`playwright.config.ts:53,73`) is one string that is both an endpoint and a
credential. Splitting it means composing the URL from a configured host and port
plus environment credentials, which is credential work. It is **PB-119** with
PB-118 as its trigger, named rather than left for a reader to rediscover
(`backlog-discipline`).

## Pillars

- P1 applies — this record precedes every edit; its scope globs list each gated
  path the change touches, checked with `pg._any(path, pg.design_scope(text))`.
- P2 applies — searched before writing: the inventory above is `grep` over
  `services/api`, `apps/web/{app,lib,components,e2e}` and the config files, not
  recollection. Minimal change: one JSON file and two loader modules, no
  settings framework, no second ladder beside **PB-106**'s policy flags.
  **No package is added, direct or transitive** — `json` is stdlib on both
  sides. The compose drift test imports `yaml`, which is already present in the
  pinned API test environment (6.0.3) and already imported by
  `services/ingest/align.py:15`; a missing parser would be a loud collection
  error, never a skipped assertion. KG impact: three new tracked files.
- P3 n/a — adds no command, route, job, hook or LLM call. The loaders are file
  reads on the existing import paths; no new execution path exists to span.
- P4 applies — six assertions, each shown failing first: the TS loader resolves
  `e2eAuthRequired.api` to 8002; an unknown profile throws; a non-empty env var
  beats the file; the Python loader returns the configured Fuseki URL, raises on
  a missing key, and the compose ports match the config. Plus the sweep below.
  Every assertion gets its own mutation, each one confirmed to have changed the
  file before the run.
- P7 applies — TS: no `any`, the JSON import is typed and the getters return
  `string`; no `use client` boundary is touched. Python: no new request or
  response model crosses an API boundary, so no Pydantic model is introduced;
  the loader raises explicitly rather than returning `None`.
- P8 n/a — emits no telemetry and touches no exporter setting; the
  `OTEL_EXPORTER_OTLP_*` variables keep their own path and appear in no app
  source (only `services/api/tests/test_template_tracing.py:127,130`).
- P9 n/a — no orchestration, no workflow engine.
- P10 n/a — no LLM call, no routing decision.
- P11 applies — the config file is repo-controlled, not untrusted input, but one
  value enters an interpreter: `playwright.config.ts` interpolates the API port
  into a shell command string for uvicorn. The loader validates the port as an
  integer in 1-65535 at the point it is read (`validate-on-the-receiving-side`),
  so a malformed config fails before it reaches a shell.
- P12 applies — this change moves no credential and adds none. Every literal
  credential stays exactly where it is and is **PB-119**'s subject, including
  `.claude/launch.json`, whose uncommitted local change the handoff holds
  untouched. `OTS_DATABASE_URL` is left alone for the reason given above.
- P13 applies — nothing gets weaker; the change adds two checks. The no-literal
  sweep is split into a proven half and a stated scope: it asserts a planted
  needle IS caught, and asserts its own walked-file count is non-empty, so a
  sweep that matched nothing cannot read as clean (`test-that-cannot-fail`,
  `aggregates-name-their-scope`). The loaders and `apps/web/config/endpoints.json` are
  its only exemptions, and the needle is built at runtime so the test file does
  not exempt itself by accident.
- P14 applies — `data/knowledge_graph.json` goes stale on three new tracked
  files and is regenerated in the same commit, with the new files `git add`ed
  first so `kg check` sees them. `apps/web/ci-baseline.json` must not rise: 38
  tsc / 543 eslint, and if either falls it is lowered in this commit. No golden
  eval fixture is touched.
- P15 applies — a missing file or key raises with the key named; it never
  returns an empty string or a default that reads like a configured value. The
  sweep reports how many files it walked alongside its verdict.
- P16 applies — the ladder is env, then file, then raise. When the file is
  absent the loader raises at import, so the API fails to start rather than
  binding a port nobody chose, and Playwright fails its config load rather than
  probing the wrong URL. There is no rung that silently substitutes localhost.

## Deviations

none

## Dependencies

none — `json` is stdlib in Python and native to Node. `yaml`, used only by the
compose drift test, is already in the pinned API test environment (6.0.3) and
already a direct import of `services/ingest/align.py`; this change adds no line
to `services/api/requirements.txt` or to `apps/web/package.json`.

## Levers

- `one-catalog`, `single-source-of-truth` — endpoints get ONE home, decided
  before the first call site is rewritten; Postgres is kept out rather than
  given a second unread home.
- `provenance-and-precedence` — env, then file, then raise. Written above
  before the code exists.
- `declared-vs-enforced` — the rule is enforced by a sweep that fails on a new
  literal, not by this document.
- `pin-unremovable-duplicates` — the compose overlap ships with a test that
  parses compose, not one that compares strings by hand.
- `test-that-cannot-fail`, `aggregates-name-their-scope` — the sweep must catch
  a planted needle and must state what it covered.
- `guards-must-be-able-to-fail`, `no-fake-offline-fallback` — a missing key
  raises; there is no localhost default to fall back to.
- `validate-on-the-receiving-side` — the port is validated where it is read,
  because it enters a shell command string.
- `docs-match-behaviour` — the three docs the port move makes stale are edited
  in the same commit.
- `backlog-discipline` — the credential half is **PB-119**, with PB-118 named
  as its trigger.
- `minimal-host-dependency` — JSON needs no parser on either side; the change
  requires nothing new of the machine.
- `grep-for-siblings` — the inventory was swept across both languages and all
  four of `app`, `lib`, `components`, `e2e` before the design was written.
- `environment-parity` — one file with named profiles, read the same way by
  dev, e2e and CI; no `ENVIRONMENT` branch is added.
