# Review — pb-143-draft-beside-objectives

Design: `.agent-rfc/designs/pb-143-draft-beside-objectives.md`

**Files:** `services/api/teleology_router.py` (one function),
`services/api/agents_router.py` (its two call sites, an import, the module
docstring), `test_llm_stub.py` and `test_step4_target_state.py`, `UserManual.md`,
backlog, archive, burndown, levers' gate readings, `handoff.md`, the
knowledge-graph fixture. All in scope by `pg._any(path, pg.design_scope(text))`.

## Measurements

**Red first**, through the route: 2 failed, 21 passed.

- A row with a measured objective: 0 drafted objectives on it, wanted 2.
- A row with a goal and no objective: the goal was **gone**, replaced by the
  draft. The backlog row said such a row was fine; it was not.

The unit test could not import `add_drafted_goals`, which did not exist.

**In the browser** (stub model, a new telecom engagement, deleted after: 204).
The O2C row held one objective (KPI calendar days, 12 → 5, Q2) and one typed gap,
and its editor was open:

| Step | Read |
|------|------|
| "Draft with AI" | The row reads 3 objectives. The open editor shows the measured one first, KPI intact, then the two drafted ones with empty measures |
| "Save outcomes" | 200; the same three; `goals` equal to their statements |
| Draft again | 200; still the same three |
| The typed gap | **Replaced** by the drafted one: PB-146 |

**Not measured:** a real model's draft; CI (nothing was pushed).

## Pass 1 — findings: 3

Scope: the whole diff, all seven groups.

1. **`grep-for-siblings`: goals with no objectives were lost too.** Found by the
   red run. The same function keeps them as the first objectives.
2. **Found, not fixed: gaps, ambitions and org themes are still replaced.** Seen
   in the browser. The owner's answer was about objectives. Filed as **PB-146**.
3. **`docs-match-behaviour`: the manual did not say what a draft does to what is
   there.** `UserManual.md` § 6 now does, including the part that is replaced.

`PATCH …/rows/{id}` with `goals` alone also leaves `objectives` as they are.
Every caller was listed: tests and one e2e spec, no screen. Left as it is.

## Pass 2 — findings: 1

Scope: every new assertion, by mutation, in a private copy; each edit confirmed
by sha256 and restored; an unmutated control passes first.

1. **`guards-must-be-able-to-fail`: a guard that did nothing.** Removing the
   helper's own blank-text check changed no result, because
   `_normalize_objectives` already drops blank text. The harness still printed
   "fired", since that entry named no test. The check is gone, the mutation now
   targets the normaliser, and the harness refuses an entry that names no test.

Re-run on the final code: **17 of 17 fired.** They cover the bug itself, new rows
without goals, replacing instead of adding, order, repeats across and within
drafts, case, projection to `goals`, an invented measure, shared ids, blank and
non-text input, which side wins a disagreement, and a lost KPI.

## Pass 3 — findings: 0

Scope: the whole diff again, after the gates. `_normalize_objectives` gives each
drafted objective its own id; the approval guard above the call is unchanged; the
write stays in the existing thread and session; no import cycle; no endpoint
literal, no credential. Nothing found.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — both existing objective helpers reused; one function for both branches.
Group 2 · Quality / safety            [x] checked — the same draft twice adds nothing; rows in review or approved are still skipped.
Group 3 · Architecture / hygiene      [x] checked — `goals` is derived from `objectives` on both writes a screen can make; manual updated; PB-146 filed.
Group 4 · Process                     [x] checked — owner's decision quoted in the design; design first; red first; staged by explicit path; not pushed.
Group 5 · Intuitive UI                [x] checked — no screen changed; read in the browser with the editor open. A real model's repeated drafts lengthen the list; each has a Remove button.
Group 6 · Signal integrity            [x] checked — "AI drafted 1 row(s)" now names text the screen shows.
Group 7 · Auth & session integrity    [x] n/a — no auth or session code.

Tests added:           test_llm_stub.py (+2), test_step4_target_state.py (+1)
Mutation-checked:      yes — 17 of 17.
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-25 on 0da9728 + this change.
                         API  full suite: 552 passed, 1 skipped in 147.39s (549 before); last line "LIVE OLLAMA TEST: NOT RUN"
                         web  npm test: 272 passed (272 before)
                         tsc --noEmit: 37 (ratchet 37)   lint: 14 errors, 10 warnings (ratchet 14)
                         ruff 0.15.20  check: All checks passed!   format --check: 187 files already formatted
                         kg check: 456 files, 219 guardrails, 1,325 edges
                         Not run: e2e (no web file changed; no spec clicks this button); CI (nothing was pushed).
```
