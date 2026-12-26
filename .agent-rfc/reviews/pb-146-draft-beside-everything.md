# Review — pb-146-draft-beside-everything

Design: `.agent-rfc/designs/pb-146-draft-beside-everything.md`

**Files:** `services/api/teleology_router.py` (`add_draft`, `_beside`),
`services/api/agents_router.py` (its two call sites, imports, the module
docstring), `test_llm_stub.py`, `test_step4_target_state.py`, `UserManual.md`,
backlog, archive, burndown, levers' gate readings, `handoff.md`, the
knowledge-graph fixture. All in the design's scope.

## Measurements

**Red first**, through the route: 1 failed, 23 passed. A row with a typed gap,
two ambitions and a cost theme: after a draft the typed gap was gone.

**In the browser** (stub model, a new telecom engagement, deleted after: 204).
The O2C row held one objective, gap, ambition and cost theme, its editor open:

| Step | Read |
|------|------|
| "Draft with AI" | Objectives 3, gaps 2, ambitions 2, themes Rev 1, Cost 2, CX 1, TTM 1. In each list the typed item is first and unchanged, the drafted one below it |
| "Save outcomes", then draft again | 200; every list the same |
| Add a gap in the editor, do not save, draft | **The unsaved gap is gone**: PB-147 |

**Not measured:** a real model's draft; CI (nothing was pushed).

## Pass 1 — findings: 3

Scope: the whole diff, all seven groups.

1. **`grep-for-siblings`: a draft also removed accepted solutions.** Accepting a
   solution option adds its title to `ambitions` (`solutions_router.py`). Same
   assignment, same fix; the route test holds two ambitions for that reason.
2. **Found, not fixed: text typed but not saved is lost when a draft returns.**
   `teleology-row-editor.tsx` resets every field when the row reloads. The API
   never sees that text, so this change cannot keep it. Filed as **PB-147**.
3. **`docs-match-behaviour`:** `UserManual.md` § 6 said the draft replaces these
   lists. It now says it adds to them, and to save first.

## Pass 2 — findings: 1

Scope: every new assertion, by mutation, in private copies; each edit confirmed
by sha256 and restored; an unmutated control passes first in each copy.

1. **One expectation was wrong, not the code.** The blank-text mutation was
   caught by the new unit test, but the harness also named the objectives test,
   which cannot fail there because `_normalize_objectives` drops blank text too.
   Expectation corrected and that mutation re-run.

**24 of 24 fired.** They cover each list being replaced, not drafted or put
first; themes dropped, missing or not saved; new and existing rows skipped;
repeats, case, blank, non-text and untrimmed text; typed text rewritten; and
PB-143's rules for objectives.

## Pass 3 — findings: 0

Scope: the whole diff again, after the gates. New lists are assigned, never
changed in place, so the JSONB write is seen; `EMPTY_ORG`'s shared lists are
copied before anything is added; the approval guard above the call is unchanged;
no import cycle, endpoint literal or credential. Nothing found.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one rule, `_beside`, for all four fields; PB-143's inline loop is gone.
Group 2 · Quality / safety            [x] checked — nothing on a row is removed; the same draft twice adds nothing.
Group 3 · Architecture / hygiene      [x] checked — one function owns what a draft does to a row; manual updated; PB-147 filed.
Group 4 · Process                     [x] checked — owner's decision quoted in the design; design first; red first; staged by explicit path; not pushed.
Group 5 · Intuitive UI                [x] checked — no screen changed; read in the browser with the editor open. Repeated drafts from a real model lengthen the lists; each item has a remove button.
Group 6 · Signal integrity            [x] checked — "AI drafted 1 row(s)" no longer hides the removal of saved text; unsaved text is PB-147.
Group 7 · Auth & session integrity    [x] n/a — no auth or session code.

Tests added:           test_llm_stub.py (+1), test_step4_target_state.py (+1)
Mutation-checked:      yes — 24 of 24.
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-27 on 1052ebd + this change.
                         API  all 59 files, as three disjoint groups run together: 237 + 143 + 174 = 554 passed, 1 skipped (552 before); "LIVE OLLAMA TEST: NOT RUN"
                         web  npm test: 272 passed (272 before)
                         tsc --noEmit: 37 (ratchet 37)   lint: 14 errors, 10 warnings (ratchet 14)
                         ruff 0.15.20  check: All checks passed!   format --check: 187 files already formatted
                         kg check: 456 files, 221 guardrails, 1,324 edges
                         Not run: e2e (no web file changed; no spec clicks this button); CI (nothing was pushed).
```
