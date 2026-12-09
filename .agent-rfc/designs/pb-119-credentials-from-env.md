---
status: active
scope:
  - services/api/Dockerfile
  - services/api/credentials.py
  - services/api/db.py
  - services/api/migrations/env.py
  - services/api/fuseki_client.py
  - services/api/tests/**
  - apps/web/config/endpoints.json
  - apps/web/lib/config/**
  - apps/web/playwright.config.ts
  - apps/web/e2e/**
  - docker-compose.yml
  - .env.example
---
# PB-119 — credentials come from the environment, not from code or config

## Problem

Owner rule, 2026-12-09: no secret may be hardcoded, **and secrets do not belong
in config files either**. Measured on `9694019`:

| Where | What |
|---|---|
| `services/api/Dockerfile:13-14` | `ENV FUSEKI_USER=admin`, `ENV FUSEKI_PASSWORD=admin` — baked into the image |
| `services/api/fuseki_client.py:13-14` | `os.getenv("FUSEKI_USER", "admin")`, same for the password |
| `services/api/db.py:34` | `postgresql+psycopg://ots:ots@localhost:5434/ots` as the committed default |
| `services/api/migrations/env.py:29` | the same URL, for Alembic |
| `apps/web/playwright.config.ts:66,90` | the same URL, twice, plus `FUSEKI_USER`/`FUSEKI_PASSWORD: "admin"` at `:69-70,93-94` |
| `docker-compose.yml:8,18,31,46,47,50` | `POSTGRES_PASSWORD: ots`, Fuseki `ADMIN_PASSWORD: admin`, `KC_BOOTSTRAP_ADMIN_PASSWORD: admin`, `FUSEKI_USER`/`FUSEKI_PASSWORD: admin`, and `ots:ots` inside `OTS_DATABASE_URL` |
| `apps/web/e2e/sso-login.spec.ts:21,31`, `apps/web/e2e/sso-required.spec.ts:23,44,75,124,144,158` | the Keycloak demo users' passwords |
| `.env.example:12` | the example line carries real-looking credentials rather than a placeholder |
| `docs/OPERATIONS.md:123` | the same, and on a port (5435) that matches nothing |

The mechanism to do this properly already exists and nothing forces its use:
`.env` is gitignored (`.gitignore:21`), `.env.example` is the committed
template, and `services/api/main.py:15` loads `.env`. Every reader also carries
a baked-in default, so the file is optional and the defaults are what actually
run. Measured: this checkout's `.env` sets **neither** `FUSEKI_USER`,
`FUSEKI_PASSWORD` nor `OTS_DATABASE_URL`, so all 421 API tests and every local
run have been using `admin`/`admin` and `ots:ots` from source.

## Approach

**`.env` becomes the only home for a credential, and the readers stop having an
opinion about what it should be.**

1. **One helper per language, and it raises.** `services/api/credentials.py`
   exposes `required(env_name, hint)`, which raises `RuntimeError` naming the
   variable and pointing at `.env.example` when the value is unset or blank.
   `apps/web/lib/config/credentials.ts` does the same for the e2e specs. The
   module is named `credentials`, not `secrets`: `services/api` is on
   `sys.path`, so a module called `secrets.py` would shadow the standard
   library's.
2. **No default, anywhere.** `fuseki_client.py` reads both values through
   `required`. `db.py` and `migrations/env.py` take `OTS_DATABASE_URL` when it
   is set — CI and compose set it — and otherwise **compose** the URL from
   `apps/web/config/endpoints.json`'s new `services.postgres`
   (host, port, database) plus `OTS_DB_USER` and `OTS_DB_PASSWORD` through
   `required`. Postgres enters the endpoints file now because, for the first
   time, something reads it; PB-118 left it out for exactly that reason.
3. **`playwright.config.ts` stops carrying credentials at all.** It passed
   `OTS_DATABASE_URL`, `FUSEKI_URL`, `FUSEKI_DATASET`, `FUSEKI_USER` and
   `FUSEKI_PASSWORD` to its two uvicorn children. All five are now unnecessary:
   the API loads `.env` itself and reads endpoints from the config file. Only
   run-specific non-secret settings stay (`OTS_AUTH_MODE`, the baseline and
   thesaurus directories, which are relative to the runner's cwd).
4. **The e2e SSO passwords are read lazily, inside the test.** A module-level
   raise would break Playwright's collection for the whole `chromium` project
   and re-break what PB-118 just unblocked, so `requiredSecret` is called in the
   test body. Those specs already cannot pass without Keycloak on :8081.
5. **compose declares each credential once, from the environment.** Every
   password becomes `${VAR:?...}`, which fails the `up` with a named variable
   rather than starting a container with a blank password. Fuseki's
   `ADMIN_PASSWORD` and the API's `FUSEKI_PASSWORD` read the **same** variable,
   so the two cannot drift.
6. **The image stops declaring both kinds of value.** The Dockerfile's two
   credential `ENV`s go. So do its `FUSEKI_URL` and `FUSEKI_DATASET` ENVs, which
   compose already sets (`:44-45`) — one home, and the endpoint belongs to the
   deployment descriptor, not the image.
7. **`services/api/tests/conftest.py` loads `.env`**, the way `main.py` does, so
   a local run sees the same credentials as the app. `load_dotenv` does not
   override an existing variable, so CI's step `env:` still wins.
8. **`.env.example` and `docs/OPERATIONS.md` carry placeholders**, never
   plausible values, and name every variable that is now required.

**Declared gaps, filed as PB-121 rather than half-done.** Two credential sites
are deliberately untouched, each for a reason that is about what can be verified
here, not about effort:

- `.github/workflows/ci-python-fastapi.yml:33-34,46,127-131` — the throwaway
  service-container credentials. The correct source is a repository secret, and
  an unset `${{ secrets.* }}` expands to an empty string, which would start
  Postgres with no password and break a CI that **has never run once** on this
  branch. That needs the owner to create the secrets first.
- `infra/keycloak/ots-realm.json` — `alex` and `jordan` with plaintext
  passwords. Keycloak's realm import does not interpolate environment
  variables, so the fix is a different import path (bootstrap the users with
  `kcadm` from `.env`), and :8081 is held by an unrelated process on this
  machine, so no replacement path could be run before claiming it works.

## Pillars

- P1 applies — this record precedes every edit; the scope globs name each gated
  path, and the two sites outside them are declared above as PB-121 rather than
  pulled in.
- P2 applies — searched first: the table above is `git grep` over tracked files,
  including a URL-credential sweep (`://user:pass@`). No package is added;
  `python-dotenv` is already a dependency and already used by `main.py:8,15`.
  The change is two small modules plus deletions. KG impact: two new tracked
  files.
- P3 n/a — no new command, route, job, hook or LLM call. The readers run on the
  existing import paths.
- P4 applies — nine assertions, each shown failing first: the Dockerfile carries
  no credential ENV; no tracked file outside `.env` holds a URL with embedded
  credentials; every compose password is an interpolation; `required` raises on
  unset and on blank; `fuseki_client` and the DB-URL composer raise when their
  variables are missing; the composed URL matches the configured host, port and
  database; the e2e specs hold no literal password. Every assertion is mutated.
- P7 applies — TS: no `any`, the helper returns `string` and throws otherwise.
  Python: no new API model, so no Pydantic model; `RuntimeError` with the
  variable named.
- P8 n/a — emits no telemetry and touches no exporter setting.
- P9 n/a — no orchestration.
- P10 n/a — no LLM call.
- P11 applies — the credential values are read from the environment and used
  only as HTTP basic auth and in a DSN handed to the driver. Nothing
  interpolates them into a shell string: the one place that did,
  `playwright.config.ts`, stops passing them entirely. A composed DSN is never
  logged; `grep` confirms no log or print statement names `DATABASE_URL`.
- P12 applies — this is the pillar the change exists for. After it, every
  credential is read by variable name from `.env` or the process environment,
  with no fallback, and `.env` stays gitignored. The two sites that remain are
  declared above and filed.
- P13 applies — nothing gets weaker. The new checks can fail: each is proved by
  a mutation that reintroduces the literal it forbids, and the URL sweep states
  the number of files it covered. The gaps are split into a proven half (the
  application, the image, compose) and a declared half (CI, the Keycloak realm).
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` goes stale on two new
  tracked files and is regenerated in the same commit, with the files `git
  add`ed first. `apps/web/ci-baseline.json` must not rise; PB-120's finding
  means the honest lint reading needs `.next-sso-required` cleared first.
- P15 applies — a missing credential raises, naming the variable; it is never an
  empty string handed to a driver, and never a default that reads like a
  configured value. `docker compose up` fails with the variable named rather
  than starting a container with a blank password.
- P16 applies — there is no second rung. The ladder is: the environment, or an
  error. Removing the defaults is precisely the removal of a rung that silently
  substituted a known password.

## Deviations

none

## Dependencies

none — `python-dotenv` is already in `services/api/requirements.txt` and already
loaded by `main.py`. No package is added to `apps/web/package.json`.

## Levers

- `provenance-and-precedence` — one ladder, written down: `OTS_DATABASE_URL`,
  else configured host and port plus required credentials, else an error.
- `declared-vs-enforced` — the rule is enforced by sweeps that fail on a
  reintroduced literal, not by this document.
- `no-fake-offline-fallback`, `guards-must-be-able-to-fail` — a missing
  credential is an error, not a quiet default; the check that enforces that is
  itself mutated.
- `single-source-of-truth`, `one-catalog` — one variable per credential, read
  by compose and by the app; the Dockerfile stops declaring values compose
  already owns.
- `environment-parity` — the same reader in dev, CI and the container; no
  `ENVIRONMENT` branch.
- `test-that-cannot-fail`, `aggregates-name-their-scope` — the URL sweep states
  how many tracked files it read and proves itself against a planted needle.
- `backlog-discipline` — the two untouched sites are PB-121, each with the
  condition that unblocks it.
- `docs-match-behaviour` — `.env.example` and `docs/OPERATIONS.md` are part of
  this change, not a follow-up.
- `grep-for-siblings` — the inventory swept both languages, the image, compose,
  the workflows and `infra/`, not just the file where the first literal was
  found.
- `validate-on-the-receiving-side` — the credential is validated where it is
  read, before it reaches a driver or an HTTP client.
