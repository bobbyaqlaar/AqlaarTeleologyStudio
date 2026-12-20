---
status: active
scope:
  - apps/web/eslint.config.mjs
  - apps/web/ci-baseline.json
  - apps/web/lib/testing/lint-ignores.test.ts
  - .github/workflows/ci-web.yml
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-120 — the eslint ratchet counts generated code, and its baseline was set on a polluted tree

## Problem

`apps/web/eslint.config.mjs` ignores Next's default dist dir `.next/**` but not
`.next-sso-required/**`, the dist dir Playwright's `sso-required` webServer
builds (`apps/web/playwright.config.ts:116` sets `OTS_NEXT_DIST_DIR`, which
`apps/web/next.config.ts:5` reads as `distDir`). `npm run lint` therefore
lints compiled chunks whenever that directory exists on a developer's machine.

Measured 2026-12-20 on `52d046d`, `npm run lint` in `apps/web`:

| Tree | Reading |
|------|---------|
| `rm -rf .next/dev/types .next-sso-required` | `✖ 24 problems (14 errors, 10 warnings)`, 19 source files listed |
| plus `.next-sso-required/` reproduced as the 245 `.js` files of `.next/dev` (rsync, 58 MB) | `✖ 15442 problems (691 errors, 14751 warnings)`, 173 files under `.next-sso-required` |

`apps/web/ci-baseline.json` commits `eslint_errors: 543`, read on `cc6f513`
(PB-113's row). Re-read in a clean worktree of `cc6f513` (same
`eslint.config.mjs` and `package.json` as HEAD) it is `22 problems (14 errors,
8 warnings)`: the 543 was never the source's count. The
code's own count is 14, so the ratchet in `.github/workflows/ci-web.yml`'s
"Lint errors do not increase" step lets **529** new errors in before it fails:
it passes trivially. CI itself never has the directory (`npm ci`, no
Playwright run), so CI's reading is already 14; what is wrong is the baseline,
and every local reading taken after an e2e run.

## Approach

1. **`eslint.config.mjs`** — add `".next-sso-required/**"` to the existing
   `globalIgnores([...])`, beside `.next/**`, in the shape the installed
   guide shows (`node_modules/next/dist/docs/01-app/03-api-reference/05-config/03-eslint.md`).
   One line. Not a `.next*/**` wildcard: the name is configured in exactly one
   place and the test below pins it, so an explicit entry says what it covers.
2. **`ci-baseline.json`** — `eslint_errors` 543 → **14**, the measured clean
   count, and the `_about` says why it moved. The ratchet goes down, never up.
3. **`lib/testing/lint-ignores.test.ts`** (under `npm test`'s `lib/**/*.test.ts`
   glob, beside `budgets.test.ts`) — asserts against **ESLint's own resolution
   of the real config**, not against the config's text (`test-the-contract`):
   - parses every Next dist dir the app configures: the `distDir` default in
     `next.config.ts` and every `OTS_NEXT_DIST_DIR` value in
     `playwright.config.ts`; fails if it finds fewer than two, or none named
     `.next-sso-required` (`test-that-cannot-fail`);
   - for each, `new ESLint({ cwd: apps/web }).isPathIgnored(<dir>/static/chunks/probe.js)`
     is `true`;
   - control: a real source file, `lib/testing/budgets.ts`, is **not** ignored,
     so the probe can answer "linted" (`gate-integrity`).
   So the next dist dir someone adds to Playwright fails this test until lint
   ignores it too (`pin-unremovable-duplicates`: the name lives in two files
   by necessity — one sets it, one must skip it — and the test parses both).
4. **`.github/workflows/ci-web.yml`** — header comment only: it says the job
   was added at "543 lint errors"; append that 543 was a polluted reading and
   the source count is 14 (PB-120). No step logic changes.

**Siblings (`grep-for-siblings`), every gitignored directory under `apps/web`
that could hold lintable files:** `node_modules` (ESLint's default ignore),
`.next`, `out`, `build` (already ignored), `.next-sso-required` (this row),
`test-results` (measured: `trace.zip`, `error-context.md`, `.last-run.json` —
nothing ESLint lints), `playwright-report` (never written: `reporter:
[["list"]]`, `playwright.config.ts:37`), `coverage` (no coverage tool: `npm test`
is `tsx --test`). Only `.next-sso-required` produces lint input. The others are
not added: a line for a directory nothing writes is decoration.

### Not done

- The 14 remaining errors are **PB-113**'s, untouched.
- The handoff and review-levers tell readers to `rm -rf .next-sso-required`
  before `npm test`/`tsc`: `tsconfig.json:31-32` deliberately includes that
  dir's generated types, so the `tsc` half of that instruction stays; the lint
  half is removed.

## Pillars

- P1 applies — this record precedes the code; each edited path is checked with `pg._any(path, pg.design_scope(text))` before its edit.
- P2 applies — no new dependency: `ESLint` is the installed `eslint@9.39.4`, and `@eslint/compat`'s `includeIgnoreFile` was considered and rejected because it is not installed (`npm ls @eslint/compat` → empty). KG impact run; the change is one config line, one number, one test, one comment.
- P3 n/a — no execution path, route, job or LLM call is added; a lint config and a unit test.
- P4 applies — the test is shown red first (the config line absent, `.next-sso-required` probe reports not ignored), then green; every assertion mutated to demand something false and each mutation confirmed by sha256 before and after, then restored; source-side mutation: drop the new ignore line.
- P7 applies — TypeScript strict, no `any`; next@16.2.9's eslint guide read from `node_modules/next/dist/docs/`; the ratchet readings for `tsc` and `lint` taken before and after.
- P8 n/a — no telemetry emitted or changed.
- P9 n/a — no orchestration.
- P10 n/a — no LLM call.
- P11 n/a — reads only the repo's own config files.
- P12 n/a — no credential touched.
- P13 applies — the ratchet **tightens** 543 → 14; one directory of generated code is excluded from lint, and the test proves the exclusion cannot reach source (`budgets.ts` must stay linted). No check, threshold or budget is weakened.
- P14 applies — `ci-baseline.json` `eslint_errors` re-measured and lowered; review-levers § Repo gates rows that quote 543 / 591 / "clear .next-sso-required for lint" updated; the KG fixture rebuilt and committed if it moves.
- P15 applies — the test fails if it parses no dist dirs or misses `.next-sso-required`, so "found nothing to check" cannot read as "all ignored"; the CI ratchet already fails when it cannot read a count.
- P16 n/a — no fallback or repair path.

## Deviations

none

## Dependencies

none

## Levers

- `gate-integrity` — the ratchet was a gate that could not fail for 529 errors; the baseline becomes the measured count, and the test's control proves `isPathIgnored` can answer false.
- `ambiguous-signals` — one `npm run lint` number meant "source errors" on CI and "source plus compiled chunks" after an e2e run.
- `test-the-contract` — asserts ESLint's resolved ignore decision, not the config file's text.
- `test-that-cannot-fail` — the dist-dir parse must find `.next-sso-required` and at least two dirs.
- `pin-unremovable-duplicates` — the dist dir name set in `playwright.config.ts` and skipped in `eslint.config.mjs`; the test parses the setter.
- `grep-for-siblings` — every gitignored directory under `apps/web` checked; only one produces lint input.
- `every-line-earns-its-place` — no ignore lines for directories nothing writes.
- `docs-match-behaviour` — `ci-web.yml`'s header, review-levers § Repo gates and the handoff stop quoting 543 as the code's count.
- `run-the-gates-ci-lists` — the lint step run as `ci-web.yml` runs it, against the new baseline.
