---
status: active
scope:
  - services/api/tests/test_credentials_from_env.py
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-138 — the credential sweep reads the working tree, so a clean checkout disagrees with this machine

## Problem

The API suite's first GitHub run (`8a9dd89`, run 50600489445) failed two tests
in `services/api/tests/test_credentials_from_env.py` that pass on this machine:

- `test_no_tracked_file_embeds_credentials_in_a_url` — expected offenders
  `[".claude/launch.json", ".github/workflows/ci-python-fastapi.yml"]`, CI
  found only the workflow;
- `test_each_exemption_still_has_something_to_exempt[.claude/launch.json]` —
  "no longer embeds credentials in a URL".

**Measured:** `git show HEAD:.claude/launch.json` holds **0** matches of
`URL_WITH_CREDENTIALS`; the working-tree file holds **1** — the owner's
uncommitted change (`OTS_DATABASE_URL=postgresql+psycopg://ots:ots@…`, 14 lines
added), which every handoff since PB-119 leaves untouched. The file was last
committed `54aad59` (2026-07-14). Both tests list tracked paths with `git
ls-files` but read each one from **disk** (`Path.read_text`), so they judge
whatever is in this working tree, not what is tracked. PB-119 added
`.claude/launch.json` to `EXEMPT` from the working tree; it was never true of the
repository.

## Approach

1. **Read what git tracks, from the index**, not the disk: one `git cat-file
   --batch` over `:<path>` for every scanned path. In CI the index is the
   checked-out commit; on a developer's machine it is what the next commit will
   contain, so a credential staged for commit is still caught and an unstaged
   local edit is not judged. The same `URL_WITH_CREDENTIALS` regex decides
   (`one-verdict`).
2. `test_each_exemption_still_has_something_to_exempt` reads the same index
   content through the same helper.
3. **`.claude/launch.json` leaves `EXEMPT`.** Its tracked content carries no
   credential. The owner's working-tree change still does; if it is ever
   staged, the sweep fails — the guard this row makes real.
4. **Red first:** with the `EXEMPT` entry removed but the disk read kept, this
   machine goes red (the sweep finds the untracked-in-index edit) — the same
   disagreement CI saw, from the other side. With the index read it is green
   here **and** in a clean worktree of the commit (CI's condition), measured.
5. PB-121's row says "`.claude/launch.json:16` carries `ots:ots`"; corrected to
   "the tracked file carries none; the owner's uncommitted change does".

## Pillars

- P1 applies — this record precedes the code; paths checked with `pg._any(path, pg.design_scope(text))`.
- P2 applies — no package; `git cat-file --batch` (git is already required by the test's `git ls-files`).
- P3 n/a — test only.
- P4 applies — red first on this machine with the disk read, green with the index read here and in a clean worktree; every new assertion mutated, plus source-side: read the disk again; restore the `EXEMPT` entry; stage a credential URL (a scratch file) and confirm the sweep catches it, then unstage.
- P7 applies — pytest; ruff check and format.
- P8 n/a — no telemetry.
- P9 n/a — no orchestration.
- P10 n/a — no LLM call.
- P11 n/a — reads this repository's own files.
- P12 applies — the sweep's verdict no longer depends on a local file; a staged credential is still refused. No credential printed: failures name paths only.
- P13 applies — an exemption is **removed**, not added; the guard covers the index, which is at least what CI covers.
- P14 n/a — no fixture or baseline.
- P15 applies — "no offenders" now means "none in what git will commit", the scope the test's name already claimed.
- P16 n/a — no fallback.

## Deviations

none

## Dependencies

none

## Levers

- `environment-parity` — this machine and a clean checkout now read the same bytes.
- `test-the-contract` — the contract is "no tracked file", so the test reads tracked content.
- `declared-vs-enforced` — an exemption declared for a credential the repository never held is removed.
- `fixture-truth` — the old reading pinned a local edit as if it were repository state.
- `one-verdict` — the same regex judges every path, read one way.
