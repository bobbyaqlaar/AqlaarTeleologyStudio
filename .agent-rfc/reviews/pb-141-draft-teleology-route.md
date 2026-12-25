# Review — pb-141-draft-teleology-route

Design: `.agent-rfc/designs/pb-141-draft-teleology-route.md`

**Files:** `services/api/agents_router.py` (one decorator moved),
`services/api/tests/test_route_handlers.py` (new),
`services/api/tests/test_llm_stub.py` (one test moved to the route, one added),
backlog, archive, burndown, levers' gate readings, `handoff.md`, the
knowledge-graph fixture.

Every gated path was checked with `pg._any(path, pg.design_scope(text))`; all in
scope. Another session (PB-142) had uncommitted edits under `apps/web/e2e` in
the same tree. Mutations, the browser check and the web gates therefore ran in a
private copy of `146cc00` plus this change; the API suite ran in the shared tree,
which differs from it in no Python file.

## Measurements

**Red first**, before the move: 4 failed, 24 passed.

| Test | Read |
|------|------|
| `test_a_teleology_draft_covers_the_stream_and_each_unit` | `422 {"loc":["body"],"msg":"Field required"}`, wanted 200 |
| `test_a_stakeholder_cannot_draft_a_teleology` | the same 422, wanted 403 |
| `test_no_route_is_bound_to_a_helper` | `draft-teleology -> _draft_context_industry`, for all three reasons |
| `test_every_agent_route_is_bound_to_its_own_handler` | the same route |

**The sweep:** 16 routers, 90 routes, plus `/health`: the 91 operations OpenAPI
lists. One was wrong, this one. After the move: none.

**In the browser** (`next dev`, API on `OTS_LLM_PROVIDER=stub`, a new telecom
engagement with the O2C map opened, then deleted: 204):

| Step | Read |
|------|------|
| "Draft with AI" on O2C | `POST …/o2c/draft-teleology` → **200**. Banner "AI drafted 1 row(s) — review measures before submitting." The row went from 0 / 0 / 0 to **2 objectives, 1 gap, 1 ambition** and four org themes, status Draft |
| Open the O2C row | The editor shows the drafted text, each sentence starting `[stub]` |
| "Draft with AI" on C2M, whose map was never opened | 409, and the banner "Drafting failed: Load the stream baseline and open the process map first." |

**Not measured:** a draft by a real model through this button; CI (nothing was
pushed). No e2e spec clicks this button.

## Pass 1 — findings: 4

Scope: the whole diff, all seven groups, and the path the fix makes reachable.

1. **`consistent-auth-gates`: the route had lost its role check too.** The helper
   has no `ConsultantDep`. Nothing leaked, since the call failed validation, but
   the answer was wrong. The refusal is now a test, made as a participant so the
   membership gate's 404 cannot stand in for it, and it asserts no model call.
2. **`test-the-contract`: the reply was all the old test read.** The moved test
   reads the rows back through `GET /teleology`, as the screen does.
3. **Found, not fixed: a draft leaves a row disagreeing with itself.** Measured
   on P2P with one objective (KPI days, target 5): after "Draft with AI" `goals`
   holds the two drafted sentences and `objectives` still holds the old one. The
   screen shows objectives; the alignment score reads goals first
   (`alignment_router.py:245`). It dates from `029ec30`, and this fix makes it
   reachable. Whether a draft replaces, adds to or leaves measured objectives is
   a product decision. Filed as **PB-143**.
4. **Found, not fixed: the editor opens on another stream's row.** With O2C
   active, the table shows O2C and the editor below shows Concept to Market:
   `loadMatrix` selects `data.rows[0]` whatever the active stream. An objective
   typed there is saved to the wrong stream. Filed as **PB-144**.

## Pass 2 — findings: 1

Scope: every new assertion, by mutation, in the private copy. Each edit is
confirmed by sha256, restored and confirmed again; a mutation counts only if the
named test fails and an unmutated control run passes.

1. **A mutation that proved nothing.** "Participant never added" used an unknown
   function unit, which the API accepts, so the participant was added and the
   test rightly passed. Replaced by one that makes the add fail (no display
   name): fired.

| Group | Mutations | Fired |
|-------|-----------|-------|
| The binding and the sweep: the bug itself, two agent paths swapped, a router `main` includes unnamed, each rule switched off or always on, both floors, a sweep reading nothing (L1–L12) | 12 | 12 |
| The route: the bug itself, no role check, a role check after the model call, nothing committed, goals / gaps / ambitions dropped, landing approved, wrong source, units left out, unmarked text, the add refused, a non-participant (D1–D13) | 13 | 13 |

The first harness run read "0 of 12" with an empty control, because the copy
lacked `README.md` and nothing had run. Those readings were discarded and the
harness now stops on a control that does not pass.

## Pass 3 — findings: 0

Scope: the whole diff again, after the gates. The router's diff is four lines
moved and nothing else; `test_step4_target_state.py` still imports the helper;
no literal endpoint and no credential in any changed file; the other session's
and the owner's files are unstaged. Nothing found.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — no existing route sweep to extend; one naming rule instead of a path-to-handler table.
Group 2 · Quality / safety            [x] checked — the route has its consultant check back, asserted; no fallback added.
Group 3 · Architecture / hygiene      [x] checked — four lines moved; SPECS and UserManual already describe the working button; two findings filed as rows.
Group 4 · Process                     [x] checked — design first; red first through the route; all 16 routers swept; staged by explicit path; not pushed.
Group 5 · Intuitive UI                [x] checked — no screen changed. Success and refusal both read in the browser; the button is disabled while drafting. PB-143 and PB-144 are what it still gets wrong. Keyboard and small viewports not re-checked.
Group 6 · Signal integrity            [x] checked — the sweep is held equal to OpenAPI's operations and is run on planted bugs.
Group 7 · Auth & session integrity    [x] checked — 403 for a participant stakeholder, before any model call; no session code touched.

Tests added:           services/api/tests/test_route_handlers.py (7), test_llm_stub.py (+1, and one moved from the function to the route)
Mutation-checked:      yes — 25 of 25, in a private copy.
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-25 on 146cc00 + this change.
                         API  full suite: 549 passed, 1 skipped in 240.44s (541 before); last line "LIVE OLLAMA TEST: NOT RUN"
                         web  npm test: 272 passed (272 before)
                         tsc --noEmit: 37 (ratchet 37)   lint: 14 errors, 10 warnings (ratchet 14)
                         ruff 0.15.20  check: All checks passed!   format --check: 187 files already formatted
                         kg check: 456 files, 215 guardrails, 1,319 edges, in a clean checkout of this commit's tree. In the shared tree it fails while PB-142's edits are uncommitted.
                         Not run: e2e (no web file changed; PB-142 holds that suite); CI (nothing was pushed).
```
