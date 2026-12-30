# Review — pb-116-ruff-format-residue

Design: `.agent-rfc/designs/pb-116-ruff-format-residue.md`

**Files:** the design's three scope globs, which are the three files
`ruff format --check .` named — `services/api/alignment_router.py`,
`services/api/engagements_router.py`, `services/api/stream_scope.py`. Nothing
else is in this change but its own two records, the backlog pair and the
knowledge-graph fixture.

**Baseline the pass is measured against**, on `126db54` before the reformat:

```
ruff check .                      All checks passed!
ruff format --check .             3 files would be reformatted, 160 already formatted  (exit 1)
API suite (Postgres + Fuseki up)  401 passed
GitHub Actions                    has executed nothing on this main — 49 commits unpushed
```

## Pass 1 — findings: 0

- `gate-integrity` — OK, and the lever that found this. `ci-python-fastapi.yml:88`
  runs `ruff format --check .` with no `continue-on-error` and no `|| true`
  (`test_governance_ci.py` asserts that of this workflow and still passes), so it
  is blocking — and it had never executed, because until `88868ae` GitHub
  rejected the workflow whole over a missing called workflow. A blocking step
  that has never run is a gate on paper. Asking what it would actually do is
  what produced this change.
- `run-the-gates-ci-lists` — OK. Run as CI lists them, with the version CI pins
  (`ruff==0.15.20`, `ci-python-fastapi.yml:73`), not a locally resolved ruff. The
  two steps are separate (`:85` lint, `:88` format) and only the second was red,
  which is why no `--fix` was run: lint was already green and a lint fix would
  be a behaviour change in a formatting commit.
- `guards-must-be-able-to-fail` — OK, shown three ways rather than argued.
  Before: `ruff format --check .` exits **1**, naming
  `services/api/alignment_router.py`, `services/api/engagements_router.py`,
  `services/api/stream_scope.py` — `3 files would be reformatted, 160 files
  already formatted`. After: exit **0**, `163 files already formatted`.
  Mutation: the `stream_scope.py` set comprehension re-joined onto one line
  makes `--check` exit **1** again with `Would reformat:
  services/api/stream_scope.py`, `1 file would be reformatted, 162 files already
  formatted`; the file was restored and `git diff` is the formatted version. So
  the green reading is the code being clean, not the check having stopped
  looking.
- `test-the-contract` — OK. The assertion is on what CI will run, byte for byte
  — the same command, the same pinned version, over the whole repository — not
  on the three files in isolation. `ruff format --check services/api/...` on
  three paths would have passed while the repository-wide step CI runs still
  failed, had there been a fourth file; the repo-wide run is what says there is
  not one.
- `one-verdict` — OK. The change is the formatter's own output, not a
  hand-written imitation of it. `ruff format` was run on the three names
  `--check` printed; no line was re-wrapped by hand, so there is no second
  opinion about what "formatted" means.
- **Behaviour unchanged, proven rather than asserted.** The three hunks are
  line-wrapping: a six-argument call rejoined (`alignment_router.py:252`), a
  list comprehension rejoined (`engagements_router.py:973`), a set comprehension
  split (`stream_scope.py:19`). The `tokenize` stream of each file, ignoring
  `NL`, `NEWLINE`, `INDENT`, `DEDENT` and `COMMENT`, is **identical** before and
  after — compared against `git show HEAD:<path>`, not against memory. Line
  counts move 406→404, 1521→1519, 33→37. The API suite is **401 passed** before
  and after.
- `no-redundant-artifacts` — OK, and this is why no test was added. The guard
  exists, is blocking, and is now demonstrably able to fail; a test in
  `services/api/tests/` asserting the same property would be a second copy of
  one gate, and that path is not in this design's scope. No `# noqa`, no
  `# fmt: off`, no per-file ignore in `pyproject.toml` — `git diff` touches
  three `.py` files and no configuration.
- `declared-vs-enforced` — OK. Nothing was made weaker to reach green: the
  enforcer is unchanged and the code it judges was fixed. The proven half is the
  local exit 0 on the pinned version; the declared gap is that GitHub has still
  executed nothing, because this `main` is unpushed.
- `ambiguous-signals` — OK. `ruff format --check .` has two readings that cannot
  be confused — a file list with exit 1, or `N files already formatted` with
  exit 0. The third reading, the one that caused this residue, is the step not
  running at all, and it is named in the archive row and in
  `docs/review-levers.md` § Repo gates rather than left to be inferred from a CI
  page that was never green because it was never red.
- `backlog-discipline` — OK. PB-116 was filed open with its evidence when it was
  found during S5, the open row is removed, the archive row carries the date,
  the three `file:line` hunks, the token-stream result, both repo-wide readings
  and the mutation; a dated close sentence sits with the other dated sentences
  in `docs/PRODUCT_BACKLOG.md`. It does **not** claim CI is green.
- `docs-match-behaviour` — OK, and checked for staleness rather than assumed.
  `grep -rn "ruff format"` over `docs/` finds the Typecheck/Lint and CI rows of
  `docs/review-levers.md`, neither of which states a format count, so neither
  becomes false. The CI row's standing sentence — that no row may be read as a
  green GitHub job while this `main` is unpushed — stays true and stays the
  reason this change is not called a CI fix.
- `grep-for-siblings` — done, following the data rather than the directory. The
  sibling of "a file ruff would reformat" is every other such file, and the
  authoritative sweep is the repo-wide `--check`: `163 files already formatted`,
  0 named. There is no fourth file.
- `small-verified-slices` — OK. One design, one review, one commit, three source
  files, no behaviour change, verified by the suite that could have caught one.

**The three levers this repository obliges a pass to declare.** **n/a** here,
and worth stating rather than implying: this change re-wraps three lines of
Python in two FastAPI routers and one helper module. It renders nothing.

- `keyboard-and-screen-reader-operable` — **n/a.** No control, no markup.
- `works-at-real-viewport-sizes` — **n/a.** Nothing renders at any viewport.
- `matches-the-existing-component-language` — **n/a.** No component. The
  formatting matches the repository's because it is the repository's declared
  formatter's output at the version CI pins.

**Next.js guide read:** none, and none was needed — `apps/web/AGENTS.md` asks
for a `node_modules/next/dist/docs/` guide before writing apps/web code. This
change touches no file under `apps/web`.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — no test added: the blocking ruff step is the guard, and a copy of it in services/api/tests/ would be a second answer to one question
Group 2 · Quality / safety            [x] checked — formatting only; tokenize streams identical before and after for all three files; API suite 401 passed either way
Group 3 · Architecture / hygiene      [x] checked — no config, no noqa, no fmt: off, no per-file ignore; PB-116 filed open, archived with evidence, open row removed
Group 4 · Process                     [x] checked — own design record because all three files are outside workshop-journey-remediation.md's scope globs; one commit, both trailers
Group 5 · Intuitive UI                [x] n/a — no screen, component or rendered control
Group 6 · Signal integrity            [x] checked — the guard shown failing (3 files), passing (163 formatted), and failing again on a deliberate re-wrap
Group 7 · Auth & session integrity    [x] n/a — no cookie, header, session, scope or auth path touched

Unverifiable-by-machine levers:
  keyboard-and-screen-reader-operable        n/a — no control, no markup
  works-at-real-viewport-sizes               n/a — nothing renders
  matches-the-existing-component-language    n/a — no component
  Declared, not ticked.

Tests added:           none, by design — see Group 1 and the design's P4
Mutation-checked:      yes — stream_scope.py's comprehension re-joined onto one line makes
                       `ruff format --check .` exit 1 naming that file (1 of 163); restored after
Fixtures re-pinned:    .agent-rfc/fixtures/knowledge_graph.json — read, not assumed: the diff is
                       three CodebaseFile last_modified timestamps and two new Guardrail nodes for
                       this design and this review. No symbol list changes, which is itself the
                       check that the reformat moved no definitions. kg check green, committed here
Gates run:             ruff==0.15.20 check .            All checks passed
                       ruff==0.15.20 format --check .   163 files already formatted, exit 0
                                                        (was: 3 would be reformatted, exit 1)
                       API suite (Postgres 5434 + Fuseki 3030 up)   401 passed
                       bash .githooks/process-gate kg check          green
Not run:               cd apps/web && npm test — no file under apps/web is touched. Playwright —
                       ots-keycloak-1 is stopped; nothing here renders. No browser walk is claimed.
GitHub Actions:        still has executed nothing. 50 commits ahead of origin/main and unpushed.
                       This change removes the API workflow's FIRST failure on a push; it is not
                       evidence that the workflow passes, and no row anywhere may be called green.
```

## Pass 2 — findings: 0

Scope: PB-105 against this design, by reading the change in `engagements_router.py`, `stream_scope.py`. The sign-off above is for this design's own work and is not repeated.

Both are still formatted with the pinned ruff 0.15.20, and so is the rest of the repository.

Run for this pass on 2026-12-30: 16 API test files that guard these designs, 185 passed; ruff 0.15.20 check and format clean. Not checked by CI.
