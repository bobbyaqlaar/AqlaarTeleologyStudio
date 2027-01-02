# Review levers

> **Inherited from AgentSmith's `docs/review-levers.md`** (framework v1.3.0,
> synced 2026-09-12). This repo's own prior lever list — its own numbered
> scheme, evolved independently before onboarding — is preserved verbatim at
> [`review-levers-history.md`](./review-levers-history.md). Six of its levers
> had no AgentSmith equivalent and were merged UPSTREAM into the framework in
> the same sync, credited there as `(from AqlaarTeleologyStudio)`: `fixture-truth`
> (Group 6) and all of Group 7 below. There is no winner and no loser here —
> this is a merge, not a fork resolution: AgentSmith is the parent this repo's
> copy inherits from and may extend locally (in **Repo gates** below, never in
> the lever text itself), and a local addition backed by a real `Caught:` is a
> candidate for merging back upstream the same way, not something to leave
> drifting in a fork.

The checklist a review pass works down. **The slug is the identifier** — order is
for reading, so levers can be reordered or regrouped without breaking a citation.

Why each one exists, and the defect it caught:
[`review-lever-notes.md`](https://github.com/bobbyaqlaar/AgentSmith/blob/main/docs/review-lever-notes.md)
in the AgentSmith framework repo (not copied locally — `single-source-of-truth`
applied to this file's own upstream pointer). `(legacy)` marks the original
standing list — kept for hygiene, exempt from needing evidence. Other marks date
an item's arrival. `(unevidenced)` marks a lever added ahead of a caught
defect, on purpose — unlike `(legacy)` it still needs a note saying why, and it
drops the mark the day it catches something. Cite one from code as
`review-levers: grep-for-siblings`.

---

## 1 · DRY & shared code

- `no-redundant-artifacts` — **(legacy)** No redundant code, files or docs at the end of a slice — dead imports and unused exports included.
- `no-copy-paste` — **(legacy)** No copy-paste functions, even renamed or in another file.
- `search-before-writing` — **(legacy)** Search existing helpers before writing a new function.
- `parameterize-dont-clone` — **(legacy)** One parameterised helper, not near-duplicates.
- `one-verdict` — **(2026-08-28)** Pass the verdict, never the ingredients to re-derive it.
- `one-catalog` — **(+)** A catalog belongs to one module; a second copy will drift.
- `pin-unremovable-duplicates` — **(++)** A duplicate you cannot remove must be pinned by a test that PARSES the other side.
- `merge-the-right-copy` — **(++++)** Merging N copies: keep the one already correct, and expect inputs none of them saw alone.

## 2 · Quality / safety

- `use-existing-apis` — **(legacy)** Prefer the repo's existing safe APIs; don't invent a parallel path.
- `consistent-auth-gates` — **(legacy)** The same auth and scope gate on every mutating route.
- `no-fake-offline-fallback` — **(legacy)** Don't hide an auth failure as "offline" or "mock".
- `environment-parity` — **(+)** Same behaviour on a dev machine, in CI, in production — and across boundaries inside the app.
- `guards-must-be-able-to-fail` — **(+)** Can this guard fail? What would it let through? Can a type checker follow it?
- `out-of-order-and-repeated` — **(++)** Two writes can arrive twice, or reversed. What does the row look like then?
- `when-the-fallback-fails` — **(2026-08-28)** When the recovery step itself fails, does control still reach the next rung?
- `validate-on-the-receiving-side` — **(++)** Validate where the value is ACCEPTED — including where it enters an interpreter.

## 3 · Architecture / product hygiene

- `single-source-of-truth` — **(legacy)** One home for catalogs and constants. Same lever as `one-catalog`, asked in an architecture review.
- `docs-match-behaviour` — **(legacy)** Docs match shipped behaviour; no stale contradictions.
- `backlog-discipline` — **(legacy)** Open in the backlog, done in the archive, with a date and evidence.
- `declared-vs-enforced` — **(+)** Every declared control needs something that reads it — including when the enforcer is a human.
- `provenance-and-precedence` — **(+)** Where can this value come from, and which source wins when two disagree?
- `minimal-host-dependency` — **(+)** What does this require of the machine beyond the package?
- `implemented-not-invoked` — **(++++)** Who calls this? Grep the entrypoints a deployment actually starts.
- `two-owners-two-cadences` — **(++++)** If both sides ship independently, the wire needs a version and a written compatibility window.

## 4 · Process (how work is done)

- `design-before-code` — **(legacy)** Brainstorm → design → spec → plan → build. No blind coding.
- `expect-re-review` — **(legacy)** Expect a thorough re-review after build; multi-pass if asked.
- `small-verified-slices` — **(legacy)** Ship small, testable slices. Verify before claiming done.
- `review-the-branch` — **(+)** Scope the pass by what the branch ships and what CI checks, not by the files you edited.
- `grep-for-siblings` — **(+)** When a fix lands, grep for its siblings — following the DATA, not the directory.
- `run-the-gates-ci-lists` — **(+)** Run the gates CI lists, not the ones you remember, against the state CI will see.

## 5 · Intuitive UI

- `intuitive-journey` — **(legacy)** The journey stays intuitive and product-shippable; no auth-mode chrome.
- `failure-is-not-a-result` — **(+)** Empty, zero and unavailable are three different things on a screen.
- `irreversible-needs-confirmation` — **(2026-09-11, unevidenced)** An action that cannot be undone — discard, reject, revoke — says so before it fires, not after.
- `no-double-submit` — **(2026-09-11, unevidenced)** A control that triggers a write is disabled, or its effect is idempotent, between click and response.
- `denied-vs-missing` — **(2026-09-11, unevidenced)** "You cannot see this" and "this does not exist" are different screens.
- `stale-data-is-labelled` — **(2026-09-11, unevidenced)** A number an operator could act on states when it was last measured.
- `keyboard-and-screen-reader-operable` — **(2026-09-11, unevidenced)** Every control reachable and usable without a mouse, and every icon-only control carries a label something can read aloud.
- `works-at-real-viewport-sizes` — **(2026-09-11, unevidenced)** No control clipped, overlapped or scroll-trapped at the sizes this screen's actual users run.
- `matches-the-existing-component-language` — **(2026-09-11, unevidenced)** A new screen reuses this app's existing spacing, type and components rather than inventing a one-off pattern.

## 6 · Signal integrity — does green mean green? **(+ new group)**

- `ambiguous-signals` — One value must not mean two things. Name "measured zero" and "never measured" apart.
- `gate-integrity` — Can this check fail? Does it verify its own output?
- `failure-mode-visibility` — When this fails, will anyone know?
- `test-the-contract` — Assert on the emitted artifact, not on the helper you just fed.
- `test-that-cannot-fail` — A sweep matching nothing, a loop over an empty collection, a guard exempting itself.
- `aggregates-name-their-scope` — **(++)** A count, a rate or a "nothing found" must state what it covered.
- `early-exit-keeps-the-record` — **(+++)** A raise or return between recording and deciding skips the record.
- `check-that-fires-on-everything` — **(2026-08-28)** A result too large to match the code is a broken query, not a discovery.
- `test-that-pins-a-defect` — **(2026-08-28)** A docstring justifying behaviour by history rather than a requirement is a lock, not diligence.
- `fixture-truth` — **(2026-09-12, from this repo)** Do not prove "not mock" by forbidding strings that real seed or shared fixtures also use — assert a unique created name, an auth header, or the signed-in chrome.

## 7 · Auth & session integrity **(2026-09-12, from this repo)**

For any cookie, bearer, or dual client/server session. Skip if the slice has no auth.

- `channel-precedence` — List every identity channel (storage, httpOnly cookie, demo headers, forwarded internal headers). Which wins, and can a weaker channel impersonate a stronger one? Write it down if two exist.
- `untrusted-headers-are-not-a-session` — Anything the browser can set is not equivalent to an httpOnly cookie. Internal headers used for same-request forwarding must be stripped on every continue path and set only after a successful server-side exchange.
- `same-request-cookie-invisibility` — `Set-Cookie` in middleware or a route is not visible to `cookies()` / the app server in that same render. If a later step in the same request must see the new value, forward it explicitly.
- `in-flight-must-not-undo-logout` — Cookie-clear and token refresh racing navigation or sign-out must not restore a session the user just ended. Use keepalive, await, or a generation/cancelled flag.
- `retry-bounds` — At most one refresh-and-retry on 401. No retry storm. A failed refresh clears the session; do not treat 401 as offline (`no-fake-offline-fallback`).

---

## Repo gates (AqlaarTeleologyStudio)

The only locally-owned section of this file — everything above is inherited.
When re-syncing from AgentSmith, replace everything above this line; never
edit lever wording here.

| Gate | This checkout |
|------|----------------|
| Unit | `cd apps/web && npm test` — **350 passed** (measured 2027-01-02 with PB-109 slice A; 336 with PB-108 slice C; 335 with slice B; 331 with slice A; 317 with PB-172 and PB-175; 316 with PB-170; 304 with PB-140 and PB-105; 301 with PB-156; 300 with PB-160; 299 with PB-139; 295 with PB-155; 294 with plan S16; 289 with PB-110; 284 with PB-126; 281 with PB-152; 279 with PB-113; 276 with PB-147; 272 with PB-129; 271 with PB-134; 269 with PB-120; 266 with PB-133; 254 on `d15b743`; 195 on `87ff0be`). Clear `apps/web/.next/dev/types` and `apps/web/.next-sso-required` first |
| API | `uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests` (bare `pytest` / `uv run pytest` collection-fail: no `psycopg`). Requires `docker compose up -d postgres fuseki` — Postgres on **5434**, Fuseki on **3030** (`docker-compose.yml:4-5,15-16`). The DB-backed tests **fail, not skip**, without them: a cold machine sees `182 passed, 8 failed, 50 errors` — **58 blocked** — every one `psycopg.OperationalError … Connection refused`. That reading is "service down", not "code broken" — with both up the suite is **1,044 passed, 2 skipped** (2027-01-02 with PB-109 slice A, in one process, as CI runs it, in 7.5 min, and in three shards side by side in 7 min; 982 with PB-108 slice C, in one process, in 10 min; 952 with slice B, in 16 min on a busy Mac; 926 with slice A; **three shards do not show a test that depends on the files before it**, and `8ebd28a` failed on CI for that, so run a new API test file after `test_connector_write_gate.py` too; 926 in three shards side by side in 7.5 min; 877 with PB-175 in 9.8 min; 788 with PB-140, three shards side by side in 4.9 min; Fuseki was OOM-killed in that run and 56 tests failed, all in four files that use it, and those four files passed whole when run again alone, 79 passed and 1 skipped; 754 with PB-105, three shards side by side in 8 min on a quiet Mac; 740 with PB-157, the three shards one after another in 26 min: side by side, on a Mac busy with other programs, two runs failed 18 and 16 tests because Fuseki did not answer in time; 739 with PB-166, three shards in 5.8 min, first try, the shard with the Fuseki tests started 20 s before the others; 733 with PB-165, three shards, one of them run again after Fuseki stopped answering; 722 with PB-164, the same way; 716 with PB-156; 691 with PB-160; 685 with PB-163: 683 in the full run, and 2 added after it; each run makes and drops its own database `ots_test_<pid>`; 673 with PB-139; 641 with PB-155, in its own dataset `ots-test-<pid>`, so shards can run side by side, shared out by the seconds in `.agent-rfc/measurements/pb-139/api-file-seconds.json` (167 s, against 540 s when shared by test count); the second skip is the restart test, which needs `OTS_RESTART_FUSEKI_CONTAINER` and says `RESTART TEST NOT RUN` under `-rs`; 630 with plan S16; 598 with PB-110; 575 with PB-126; 565 with PB-154; 556 with PB-153; 555 with PB-113; 554 with PB-146; 552 with PB-143; 549 with PB-141; 541 with PB-129; the skip is the opt-in live ollama test, and the run's last lines say `LIVE OLLAMA TEST: NOT RUN`; 496 with PB-130, Fuseki at `-Xmx1g`; 495 with PB-137, on the long-lived database **and** on a new empty one — PB-137 made `conftest.py` build the schema the way `main.lifespan` does, so CI's empty database no longer fails nine tests, and a machine with no `.env` still runs the unit tests with a named warning; since PB-138 the credential sweep reads the git index, not the working tree, so a local uncommitted edit cannot make this machine and CI disagree; 493 with PB-135; 492 with PB-123; 489 with PB-132; 483 with PB-131; 470 with PB-130; 468 on `d4747e0`; 412 on `87ff0be`, 2026-12-09; 397 on `e313128`, 2026-12-05) |
| E2E on a production build | `cd apps/web && npm run test:e2e:production` — **10 passed** (2027-01-02, PB-109 slice A). `playwright.production.config.ts` builds into `.next-production`, starts it, and answers from the spec's own API, so it needs no Docker service. Run it for any change to `requireEngagement`, the files beside `app/engagements/[id]/error.tsx`, or a Next.js upgrade: it is what notices if the experimental `authInterrupts` changes. **No CI job runs it** |
| E2E | Playwright 1.61.1, projects `chromium` and `sso-required`, under `apps/web`. **Every wait length comes from `apps/web/lib/testing/budgets.ts`** since PB-128 — `UI_SETTLE` 30s, `API_WRITE` 30s, `BASELINE_LOAD` 90s, `SSO_CALLBACK` 15s, `MODEL_STEP` 30s (300s until PB-129), and `testTimeoutFor(modelSteps)` for the per-test timeout; `budgets.test.ts` fails if a bare literal returns to any `.ts` under `e2e/`, if the config stops deriving its own, or if `MODEL_STEP` leaves the range between the stub's measured 2.53s and the 79.0s a real local model needs. **The suite runs on a stub model since PB-129** (`OTS_LLM_PROVIDER=stub` in both API `webServer` entries), so **a green e2e run says nothing about a real model**: that path is `OTS_LIVE_OLLAMA=1 … pytest services/api/tests/test_llm_live_ollama.py`, which is opt-in, and every API run that skips it prints `LIVE OLLAMA TEST: NOT RUN`. **Both projects together, 2027-01-02 with PB-109 slice A: 84 passed** in 5.8 min; with PB-108 slice C: 77 passed in 9.0 min; with slice B: 75 passed in 15.5 min on a busy Mac; with slice A: 71 passed in 6.2 min; with PB-175: 69 passed in 11.5 min on a busy Mac; with PB-170: 69 passed in 8.3 min; with PB-140: 66 passed in 7.8 min; with PB-105: 66 passed in 7.9 min; with PB-157: 64 passed in 11.2 min on a busy Mac; with PB-166: 64 passed in 6.6 min; with PB-165: 63 passed, 1 failed in 7.9 min (`ontology-add-concept`, "refused by the rules": the message was scrolled 13.5% out of view; it then passed three times in a row); with PB-164: 63 passed, 1 failed in 15.4 min on a busy machine (the first test, on a cold compile; it then passed three times in a row, so all 64 have passed); with PB-156: 64 passed in 7.4 min (61 in 6.2 min with PB-160; 60 in 8.0 min with PB-163), in the database `ots_e2e`, which the run deletes; it stops if an API is already on :8000 or :8002. Before it, with PB-139: 59 passed, 1 failed in 13.4 min (the first test, on an 18.6 s cold compile; it passed when run again, so all 60 have passed), in the dataset `ots-e2e`, which the run deletes (47 in 10.6 min with PB-155; 47 in 13.5 min with plan S16; 40 in 9.6 min with PB-110; 32 in 8.3 min with PB-126; `npx playwright test --workers=1`, Keycloak up, Fuseki restarted first). Measured 2026-12-27 with PB-150, on the stub, `--project=chromium --workers=1`: **22 passed** in 4.1 min, plus the 2 `sso-login` tests, which failed in that run for want of `OTS_E2E_SSO_PASSWORD_*` in the shell and passed on their own with them (21 passed, 2 skipped with PB-149, Keycloak down); an earlier run that day lost `seed-promote` to an OOM-killed Fuseki, PB-130 (17 passed with PB-148; 12 passed with PB-147; 8 passed with PB-142; 4 passed, 4 failed before it); the skips are the two `sso-login` tests, which skip themselves without Keycloak. A spec with a second person in it must add them with `addParticipant` (`e2e/lib/api.ts`): creation adds only the creator, and everyone else gets 404 (PB-047). If several specs fail on pages that never load, check `docker ps` first: Fuseki was OOM-killed in the middle of one run (PB-130). The two specs calling `runDemoRecordingFlow` set `testTimeoutFor(2)` = 360s and that helper refuses to start without it. Host memory still slows the dev servers on this 8 GB machine (**PB-130**). **No gate runs this suite. It is local-only** — it appears in no file in `.github/workflows/`, so a green CI run says nothing about the e2e journey. Putting it in CI (browsers, plus Postgres, Fuseki and Keycloak as services) is its own slice and is out of scope for plan S14. Both projects need Postgres 5434 and Fuseki 3030; `baseURL` is `http://localhost:3100`. **The sign-in tests, 2026-12-27 with PB-151: 9 passed** in 33.7s (`npx playwright test sso-login sso-required --workers=1`, Keycloak up, `OTS_E2E_SSO_PASSWORD_*` in the shell; 5 passed, 4 failed before). If they fail with 401, the Keycloak container is older than the realm file: recreate it. Keycloak on **8081** is wanted by `sso-required`, which **fails closed** without it (`apps/web/playwright.config.ts:11-13`); `chromium` `testIgnore`s that one spec (`:29`), so Keycloak is not why `chromium` does not run. What stops `chromium` here is a **port conflict**: the runner brings up **all four** `webServer` entries whichever project is selected (`:38-98`), the third binds the auth-required API port — **`apps/web/config/endpoints.json`** `profiles.e2eAuthRequired.api` since PB-118, read through `apps/web/lib/config/endpoints.ts`, and moved to **8002** on 2026-12-09 for exactly this reason. It was **8001**, which is held by `track-a-api-1` — a container belonging to another project on this machine — which answers `GET /api/v1/engagements` with **404**. The readiness rule is `statusCode >= 200 && statusCode < 404` (`apps/web/node_modules/playwright-core/lib/coreBundle.js:8224`), so a 404 reads as *absent*: Playwright starts its own uvicorn, that one cannot bind, and the run aborts on the 120s timeout before the first test. Measured 2026-12-09 on `87ff0be` with `lsof -nP -iTCP:8001 -sTCP:LISTEN` and `docker ps`. Freeing 8001 is an owner decision — the container is not this project's |
| CI | `.github/workflows/` holds **nine** files: `agentsmith-gates.yml`, `cd-production.yml`, `cd-staging.yml`, `ci-python-fastapi.yml`, `ci-web.yml`, `eval-fairness.yml`, `eval-hallucination.yml`, `eval-scorecard.yml`, `eval-security.yml`. **`eval-ttft-live.yml` still does not exist**, and as of `88868ae` (plan S4) nothing calls it: the `eval-ttft-live` job that did was removed, so `ci-python-fastapi.yml` loads and its ruff, `kg check`, RFC-gate and API-suite steps can run. `services/api/tests/test_ci_workflow_refs.py::test_every_called_workflow_exists` fails if any workflow here calls a `./`-local workflow that is not on disk. **GitHub first ran this `main` on 2026-12-20**, at the owner's word, and it took four pushes to go green. `35bf1c7`: CI: Web passed; Python and gates failed at "Set up job" (`@v3.0.0` was never a tag). `ed5e1ee` (PB-135, repinned to `v4.1.2`): gates, ruff, evals and security passed; `kg check` and `rules check` failed on outputs made by AgentSmith 4.0.1. `8a9dd89` (PB-136): the API suite ran for the first time, **482 passed, 11 failed** — nine on CI's empty database (PB-137), two on a credential sweep that read this machine's working tree (PB-138). **`791f4ed`: every CI workflow green** — AgentSmith gates, CI: Web (271 unit tests), CI: Python/FastAPI (ruff, knowledge graph, RFC gate, **API 495 passed**, evals, security). `test_ci_workflow_refs.py::test_every_agentsmith_pin_is_the_declared_release` holds every pin to `providers.json`'s release. This machine and CI both run AgentSmith **4.1.2**. **CD: Production Deploy** is skipped until the repository variable `DEPLOY_PRODUCTION_ENABLED` is `true` (PB-153); switched on, it needs the web CI green for the same commit as well as the Python CI (PB-154), and without `DEPLOY_COMMAND` it refuses and fails — a red run by design (PB-070) until the owner sets that secret. The eval suites pass as **not gradable** (no datasets), so they prove nothing yet. |
| Web CI | `.github/workflows/ci-web.yml` (plan S5) — `actions/setup-node@v4` on Node 22, `npm ci` in `apps/web`, then three steps tagged `# agentsmith:gate`: **`Unit (npm test)`**, blocking; **`Type errors do not increase`** and **`Lint errors do not increase`**, a ratchet against `apps/web/ci-baseline.json` (`tsc_errors` **0** since PB-113, `eslint_errors` **14** since PB-120), and a fourth, blocking: **`Production build (npm run build)`** (PB-113), judged by exit code because `next build` prints "Compiled successfully" before it type-checks. The ratchet fails when a count **rises**, and fails when the count **cannot be read** — an empty parse is not zero. Both were run by hand against a zeroed baseline and exited **1**; against the committed one they print `38 / 38` and `543 / 543` and exit **0** (run as CI runs them, 2026-12-09 on `87ff0be`: all three steps exit 0, `Unit (npm test)` 195 pass). Clear `apps/web/.next/dev/types` **and `apps/web/.next-sso-required`** before a `tsc` reading: `tsconfig.json` includes both dirs' generated types, so `tsc` reads above the baseline. `lint` no longer needs it: since **PB-120** `eslint.config.mjs` ignores `.next-sso-required/**`, and `lib/testing/lint-ignores.test.ts` fails if any Next dist dir the app configures is linted. The lint step, run by hand as CI runs it on 2026-12-20, exits 0 at baseline 14 and **1** at 13. CI never has either dir, because it runs `npm ci` and lints without running Playwright. Playwright is **not** in this job, and not in any other — see the E2E row — so a green run says nothing about the e2e suite. Lower the baseline when you fix errors; raising it needs an owner-approved deviation — the residue is **PB-113** |
| Typecheck/Lint | `cd apps/web && npx tsc --noEmit` and `cd apps/web && npm run lint`. **`tsc` is clean: 0 errors since PB-113 (2026-12-27)**, and must stay so, because `next build` type-checks and stops at the first one. `lint` is still red: **21 problems: 14 errors, 7 warnings** (`lint`, re-measured 2027-01-02). The old `9256 problems: 543 errors, 8713 warnings` was **mostly generated code**: `eslint.config.mjs` ignored `.next/**` but not `.next-sso-required/**`, the dist dir Playwright's fourth webServer builds (`next.config.ts`, `OTS_NEXT_DIST_DIR`). With that directory reproduced (the 245 `.js` files of `.next/dev`) lint read **691** on 2026-12-20. **PB-120** added the ignore (lint now reads 14 with the directory present) and lowered the ratchet `eslint_errors` 543 → 14. The `tsc` count fell from 45 when PB-117 landed on 2026-12-05, to **37** when PB-133 removed a false `source` type on 2026-12-12, and to **0** with PB-113 on 2026-12-27; `apps/web/ci-baseline.json` was lowered both times; `tsc` is clean here because `tsconfig.json` names those generated dirs explicitly and this reading deleted them first. `tsc` is a zero-demand gate now; a red `lint` run is **not** a reason to stop a slice. What is now a gate is the **Web CI** ratchet above: a slice that RAISES either count fails CI. The residue is **PB-113** |
| Docs queue | Open: `docs/PRODUCT_BACKLOG.md`. Done: `docs/PRODUCT_ARCHIVE.md` with date + evidence. Progress: `docs/BURNDOWN.md`, updated in the same commit as any row or plan slice that moves. Its check, run by hand from the file, must print `burndown: MATCH`; on 2026-12-12 it found PB-124 landed with no row anywhere. It is a manual review aid, **not** a gate: nothing in CI runs it |
| Product docs | `docs/SPECS.md`, `docs/OPERATIONS.md`, `docs/UserManual.md`, `docs/manual-test-script.md` |
