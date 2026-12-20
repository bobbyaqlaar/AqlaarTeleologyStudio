# Review — pb-120-lint-ratchet-generated-code

Design: `.agent-rfc/designs/pb-120-lint-ratchet-generated-code.md`

**Files:** `apps/web/eslint.config.mjs`, `apps/web/ci-baseline.json`,
`apps/web/lib/testing/lint-ignores.test.ts` (new),
`.github/workflows/ci-web.yml` (header comment only), `docs/PRODUCT_BACKLOG.md`,
`docs/PRODUCT_ARCHIVE.md`, `docs/BURNDOWN.md`, `docs/review-levers.md`,
`handoff.md`, `.agent-rfc/fixtures/knowledge_graph.json`.

Every gated path was checked with `pg._any(path, pg.design_scope(text))` before
its edit; all in scope, no widening. Three files outside scope were **mutated
and restored by hash only** (Pass 1, S2/S3 and S1 rows): `playwright.config.ts`,
`next.config.ts`, and `eslint.config.mjs` (in scope). None is in the diff.

**Next.js guide read** (`apps/web/AGENTS.md`, next@16.2.9):
`node_modules/next/dist/docs/01-app/03-api-reference/05-config/03-eslint.md` —
its `globalIgnores([...])` block, "Override default ignores of
eslint-config-next", is the shape the new line joins; the guide lists only the
defaults (`.next/**`, `out/**`, `build/**`, `next-env.d.ts`) and says nothing
of a custom `distDir`, which is why one set by `OTS_NEXT_DIST_DIR` was missed.

## Measurements

All on `52d046d`, `npm run lint` in `apps/web`, 2026-12-20.

| Tree | Reading |
|------|---------|
| clean (`.next/dev/types`, `.next-sso-required` removed), before the fix | `24 problems (14 errors, 10 warnings)` |
| `.next-sso-required/` reproduced as the 245 `.js` files of `.next/dev` (58 MB), before the fix | `15442 problems (691 errors, 14751 warnings)`; 173 listed files under it |
| same 245 files present, after the fix | `24 problems (14 errors, 10 warnings)`; 0 lines naming `.next-sso-required` |
| `cc6f513` (where 543 was recorded) in a clean detached worktree, `node_modules` symlinked; `eslint.config.mjs` and `package.json` identical to HEAD | `22 problems (14 errors, 8 warnings)` |
| CI's "Lint errors do not increase" step, extracted from `ci-web.yml` and run by hand, baseline 14 | `eslint errors: 14   baseline: 14`, exit 0 |
| same, baseline lowered to 13 (sha256 `569292b6…` → `7cf871b1…`, restored to `569292b6…`) | `❌ lint errors rose from 13 to 14`, exit **1** |

## Pass 1 — findings: 3

Scope: the whole diff, against every group of `docs/review-levers.md`.

1. **`docs-match-behaviour` / measure-before-you-write.** The first draft of
   the `ci-web.yml` header said "the source's own count was 14" at the commit
   that added the job. That had not been measured. Reworded at once to what
   had been; then measured (finding 2) and restated with the measurement.
2. **`ambiguous-signals` / measure-before-you-write.** The design, the
   baseline's `_about` and the archive row said 543 "was read on a tree
   carrying" the dist dir: the backlog row's inference, never measured.
   Measured: `cc6f513` in a clean worktree reads **14 errors**, so 543 was
   never the source's count. At `cc6f513`, `.next-sso-required` was already the
   only configured dist dir lint did not ignore (`playwright.config.ts:93`).
   All four texts now state the measurement.
3. **`docs-match-behaviour`.** The levers doc said lint read 691 "with that
   directory present"; it was a reproduction, not a Playwright-built
   directory. Now says how it was reproduced.

**Tests and mutations.** `lint-ignores.test.ts` was red before the config line
(`not ok 2 — eslint lints .next-sso-required/`), green after. Seven mutations,
each confirmed by sha256 to change the file, run, and restored to its original
hash:

| Mutation | Fired |
|----------|-------|
| M1 test 1 demands `.next-missing` | `not ok 1` |
| M2 test 1 demands `.next-sso-requiredX` | `not ok 1` |
| M3 test 2 demands the dist dirs be linted | `not ok 2` |
| M4 test 3 demands source be ignored | `not ok 3` |
| S1 the new ignore line removed | `not ok 2` |
| S2 Playwright builds into `.next-e2e` instead | `not ok 1`, `not ok 2` |
| S3 `next.config.ts` default quoted with `'` | `not ok 1` |

S2 is the regression the test exists for: a new dist dir that lint would read.

## Pass 2 — findings: 1

Scope: the whole diff again, after Pass 1's fixes.

1. **`ambiguous-signals`.** The rewritten `_about` used "The rest" twice in
   one sentence: once for the 529 generated-code errors, once for PB-113's
   residue. Now "the other 529".

Checked and clean: the test uses ESLint's own `isPathIgnored` on paths, so it
needs no generated files on disk and reads the same on CI (`npm ci` installs
`eslint`; `environment-parity`); the new test file is itself linted and typed
(lint 14, `tsc` 37 after it was added); `.next` and `.next-sso-required` are the
only dist dirs in either config; the ratchet's own logic is unchanged.

## Pass 3 — findings: 0

Scope: the whole diff, all seven groups. Re-read the four texts that quote
543, the burndown check (`burndown: MATCH`), and the levers rows against the
measurements table. Nothing found.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — the dist-dir name is set in playwright.config.ts and skipped in eslint.config.mjs; it cannot live in one place (one file sets an env var, the other is a glob list), so the test parses the setter and asks ESLint (`pin-unremovable-duplicates`). No helper, no new module. No ignore lines for directories nothing writes.
Group 2 · Quality / safety            [x] checked — `environment-parity`: the test needs no generated dir on disk and runs under CI's `npm test`. No route, write, auth or fallback path touched.
Group 3 · Architecture / hygiene      [x] checked — `declared-vs-enforced`: the ratchet now enforces the measured 14, not a number 529 looser. `docs-match-behaviour`: ci-web.yml header, ci-baseline _about, levers § Repo gates (Unit, Web CI, Typecheck/Lint), PB-113's row, the handoff. PB-120 archived with evidence; the 14 remaining errors stay PB-113's.
Group 4 · Process                     [x] checked — design written and scope-checked before code; test shown red before the fix; staged by explicit path; one commit with both trailers. The three pre-session tree entries are not staged. `grep-for-siblings`: every gitignored dir under apps/web checked; only .next-sso-required produces lint input.
Group 5 · Intuitive UI                [x] n/a — no screen or control changes.
Group 6 · Signal integrity            [x] checked — `gate-integrity`: the ratchet step proven to fail at 13 and pass at 14; the test's control proves isPathIgnored can say "linted". `test-that-cannot-fail`: the parse must find `.next` and `.next-sso-required`. 7 mutations, all fired, all restored by hash.
Group 7 · Auth & session integrity    [x] n/a — no cookie, header, token or route-access change.

Tests added:           apps/web/lib/testing/lint-ignores.test.ts — three: the dist-dir parse finds both configured dirs; ESLint ignores every one; ESLint still lints lib/testing/budgets.ts.
Mutation-checked:      yes — 7 (4 test-side, 3 source-side), all fired. See Pass 1.
Fixtures re-pinned:    apps/web/ci-baseline.json eslint_errors 543 -> 14 (lowered); KG fixture rebuilt.
Gates run:             2026-12-20 on 52d046d + this change.
                         Unit cd apps/web && npm test, .next/dev/types and .next-sso-required cleared first
                              269 pass, 0 fail (266 before; +3)
                         API  uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests
                              489 passed in 272.85s (489 before; no API file in this commit)
                         tsc 37 (unchanged); lint 14 errors, 10 warnings (unchanged); CI lint step exit 0 at 14/14, exit 1 at 13
                         ruff 0.15.20  check: All checks passed!   format --check: 177 files already formatted
                         bash .githooks/process-gate kg check: ✅ 450 files, 197 guardrails, 128 edges (449 / 195 / 128 before; the new test file)
                         No browser or e2e run: nothing on screen changes, and the journey cannot finish on this 8 GB host (PB-130).
```
