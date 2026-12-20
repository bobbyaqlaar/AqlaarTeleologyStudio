# Review — pb-138-credential-sweep-reads-the-index

Design: `.agent-rfc/designs/pb-138-credential-sweep-reads-the-index.md`

**Files:** `services/api/tests/test_credentials_from_env.py`,
`docs/PRODUCT_BACKLOG.md` (PB-121's row corrected), `docs/PRODUCT_ARCHIVE.md`,
`docs/BURNDOWN.md`, `docs/review-levers.md`, `handoff.md`,
`.agent-rfc/fixtures/knowledge_graph.json`.

The gated path was checked with `pg._any(path, pg.design_scope(text))`; in
scope. `.claude/launch.json` is **not** touched: the owner's working-tree change
stays as it is.

## Measurements

| What | Reading |
|------|---------|
| CI run 50600489445 (`8a9dd89`) | `test_no_tracked_file_embeds_credentials_in_a_url` and `test_each_exemption_still_has_something_to_exempt[.claude/launch.json]` **failed**; both pass on this machine |
| `URL_WITH_CREDENTIALS` matches in `git show HEAD:.claude/launch.json` / the working-tree file | **0** / **1** (the owner's uncommitted 14-line change) |
| `EXEMPT` entry removed, disk read kept, this machine | **red**: offenders `['.claude/launch.json', '.github/workflows/ci-python-fastapi.yml']` |
| Index read, this machine (uncommitted edit still on disk) | 11 passed |
| Index read, clean worktree of `HEAD` with only this test file staged (CI's condition) | **11 passed** |
| Full API suite | 495 passed (one parametrized case fewer: `EXEMPT` lost an entry) |

## Pass 1 — findings: 1

Scope: the whole diff, all seven groups, measured in CI's condition.

1. **Found against PB-137, not this row** — measuring this test in a clean
   worktree **with no `.env`** showed PB-137's session fixture erroring five
   unit tests (`test_ci_workflow_refs.py`) that need no database. Fixed and
   recorded under PB-137's own record (its Pass 3), in the commit before this
   one (`2f80f98`), so each row's commit carries its own change.

**Mutations** — each confirmed by sha256 and restored; all fired:

| Mutation | Fired |
|----------|-------|
| M1 demands an index entry be missing | both sweep tests |
| M2 demands the remaining exemption not match | `test_each_exemption_still_has_something_to_exempt` |
| S1 the sweep reads the disk again | `test_no_tracked_file_embeds_credentials_in_a_url` |
| S2 `.claude/launch.json` exempt again | both |
| S3 a credential URL in a new file, **staged and never committed** (`services/api/zz_pb138_probe.py`) | `test_no_tracked_file_embeds_credentials_in_a_url`; probe unstaged and deleted after (`git status` empty for it) |

S3 is the guard this change must keep: reading the index, not `HEAD`, still
catches a credential on its way into a commit.

## Pass 2 — findings: 0

Scope: the whole diff again. Checked: `git cat-file --batch` output is parsed
by the size in each header, so a file containing newlines or binary bytes
cannot shift the next path's content; a path absent from the index fails by
name, not silently; failure messages name paths, never file content; PB-121's
corrected sentence matches the measurement. Nothing found.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one reader (`tracked_text`) for both tests; the one regex decides.
Group 2 · Quality / safety            [x] checked — `environment-parity`: this machine and a clean checkout read the same bytes; a staged credential is still refused (S3). Nothing printed but paths.
Group 3 · Architecture / hygiene      [x] checked — `declared-vs-enforced`: an exemption for a credential the repository never held is removed; PB-121's row corrected. PB-138 opened and archived with evidence.
Group 4 · Process                     [x] checked — reproduced from both sides before the change; design first; red first; the PB-137 regression found here committed separately under PB-137; staged by explicit path; not pushed.
Group 5 · Intuitive UI                [x] n/a — no screen.
Group 6 · Signal integrity            [x] checked — `test-the-contract`: "no tracked file" now reads tracked content. 5 mutations, all fired.
Group 7 · Auth & session integrity    [x] n/a — no cookie, header, token or route-access change.

Tests changed:         services/api/tests/test_credentials_from_env.py — the sweep and the exemption check read the git index; `.claude/launch.json` leaves EXEMPT.
Mutation-checked:      yes — 5 (2 test-side, 3 source-side), all fired.
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-20 on 2f80f98 + this change.
                         API  full suite: 495 passed in 155.21s
                         credentials tests in a clean worktree of HEAD: 11 passed
                         ruff 0.15.20  check and format clean
                         bash .githooks/process-gate kg check: ✅ 452 files, 209 guardrails, 1,312 edges
```
