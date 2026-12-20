# Review — pb-123-one-process-state-builder

Design: `.agent-rfc/designs/pb-123-one-process-state-builder.md`

**Files:** `services/api/process_router.py`, `services/api/agents_router.py`,
`services/api/tests/test_process_state_stamp.py` (new),
`docs/PRODUCT_BACKLOG.md`, `docs/PRODUCT_ARCHIVE.md`, `docs/BURNDOWN.md`,
`docs/review-levers.md`, `handoff.md`, `.agent-rfc/fixtures/knowledge_graph.json`.

Every gated path was checked with `pg._any(path, pg.design_scope(text))` before
its edit; all in scope, no widening. No web file changes, so no Next.js guide
applies; `apps/web` gates were still run (below).

## Measurements

On `21e4674`, through `main.app` (TestClient, consultant headers) against the
live Postgres on 5434, a fresh engagement's `o2c`, 2026-12-20:

| Step | Before the fix | After |
|------|----------------|-------|
| `GET` stamp | `…05:55:56.643340+00:00` | a stamp |
| `POST …/apply-bpmn-edit` (`rename` first task) | **200, `updatedAt: None`** | 200, a stamp that moved and equals the next `GET`'s |
| `PUT` quoting the edit's stamp | **200 on `None`** — no precondition at all | 200 |
| `PUT` quoting the pre-edit stamp | (not reachable as a test: the edit gave nothing to compare) | **409** |

## Pass 1 — findings: 2

Scope: the whole diff, against every group of `docs/review-levers.md`.

1. **`test-that-cannot-fail`.** The first AST sweep looked for direct
   `ProcessStateModel(...)` calls and demanded exactly one, inside `from_row`.
   `from_row` builds with `cls(...)`, so after the fix the sweep found **none**
   and failed for the wrong reason. Reworded to the real invariant: the class
   (found by the sweep, in `process_router.py`) defines `from_row`, and **no**
   module builds the model any other way.
2. **`guards-must-be-able-to-fail` — what does the guard let through?** That
   sweep only saw calls inside functions and only the direct-call form, so a
   module-level construction or `ProcessStateModel.model_validate(...)` /
   `model_construct(...)` — Pydantic's ways round the constructor — would pass.
   Widened to every call in the module, both forms. S3 below
   (`model_construct` without the stamp) is the mutation that proves it.

Checked and clean: every route declaring `response_model=ProcessStateModel`
(`process_router.py` GET / PUT / PATCH, `agents_router.py` `apply-bpmn-edit`)
returns `from_row`, so the newly required field cannot 500 a route that
returned a dict; `ProcessStateRow` is still used in `agents_router.py`, so no
dead import; `apply_bpmn_edit` stays a sync `def` (PB-132's rule); the
existing fake-session tests set `updated_at` on their rows and still pass; the
S15 compatibility test `test_no_precondition_still_saves` is untouched and
green.

**Tests and mutations.** `test_process_state_stamp.py` — three tests, all red
before the fix (two constructions found; the field not required; the edit's
stamp `None`), green after. Thirteen mutations, each confirmed by sha256 to
change the file, run, and restored to its original hash:

| Mutation | Fired |
|----------|-------|
| M1 the sweep demands a module that does not exist | one_builder |
| M2 demands a second method on the class | one_builder |
| M3 demands a direct construction exist | one_builder |
| M4 demands the stamp optional | stamp_is_required |
| M5 demands the edit return no stamp | contract |
| M6 demands the stamp unmoved | contract |
| M7 demands the reply differ from the row | contract |
| M8 demands the stale save succeed | contract |
| M9 demands the fresh save be refused | contract |
| S1 `from_row` leaves the stamp out | contract (validation error → 500) |
| S2 `apply_bpmn_edit` builds the model directly, stamp included | one_builder |
| S3 `apply_bpmn_edit` uses `model_construct` without the stamp | one_builder, contract |
| S4 the stamp optional again | stamp_is_required |

S2 is the regression the sweep exists for: a correct-looking second builder is
how this row started. S3 is the defect itself, restored by another route.

## Pass 2 — findings: 0

Scope: the whole diff again after Pass 1, all seven groups. Re-read the new
comment on `updated_at` (no stale line number, says why it is required), the
archive row and handoff against the measurements table, the burndown
(`burndown: MATCH`), and the web type's comment (still true: optional for an
API that predates the field). Nothing found.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — two builders became one, on the model (`from_row`); the survivor is the copy that was already correct (`merge-the-right-copy`); no private-name import across modules.
Group 2 · Quality / safety            [x] checked — `guards-must-be-able-to-fail`: the sweep catches direct, module-level and Pydantic bypass constructions (Pass 1 #2). Every route answering with the model goes through from_row, so the required field cannot turn a reply into a 500.
Group 3 · Architecture / hygiene      [x] checked — `declared-vs-enforced`: S15 declared every process-state reply carries a precondition; now all four do, the field is required, and a test drives the edit path's precondition end to end. `two-owners-two-cadences`: the web type stays optional, as S15 set it. PB-123 archived with evidence.
Group 4 · Process                     [x] checked — design written and scope-checked before code; tests shown red before the fix; staged by explicit path; one commit with both trailers. The three pre-session tree entries are not staged.
Group 5 · Intuitive UI                [x] n/a — no screen changes; process-workspace still reloads after an applied edit, which is correct.
Group 6 · Signal integrity            [x] checked — `ambiguous-signals`: `updatedAt: null` meant both "no stamp sent" and, to the save route, "no precondition"; a reply can no longer carry it. `test-the-contract`: the live test reads HTTP replies and quotes them back. 13 mutations, all fired, all restored by hash.
Group 7 · Auth & session integrity    [x] n/a — no cookie, header, token or route-access change; the tests use the suite's existing consultant headers.

Tests added:           services/api/tests/test_process_state_stamp.py — three: one builder (AST sweep of every services/api/*.py); the stamp is required; on the live DB an applied AI edit returns a stamp that moved and equals the row's, the pre-edit stamp is refused (409) and the edit's accepted (200).
Mutation-checked:      yes — 13 (9 test-side, 4 source-side), all fired. See Pass 1.
Fixtures re-pinned:    KG fixture rebuilt; no baseline moved.
Gates run:             2026-12-20 on 21e4674 + this change.
                         Unit cd apps/web && npm test, .next/dev/types and .next-sso-required cleared first
                              271 pass, 0 fail (unchanged; no web file in this commit)
                         API  uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests
                              492 passed in 189.76s (489 before; +3, the new file)
                         tsc 37 (unchanged); lint 14 errors, 10 warnings (unchanged)
                         ruff 0.15.20  check: All checks passed!   format --check: 178 files already formatted (177 + the new test)
                         bash .githooks/process-gate kg check: ✅ 451 files, 201 guardrails, 129 edges (450 / 199 / 128 before)
                         No browser or e2e run: nothing on screen changes, and the journey cannot finish on this 8 GB host (PB-130).
```
