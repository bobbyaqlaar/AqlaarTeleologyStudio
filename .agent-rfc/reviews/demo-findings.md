# Review — PB-170 to PB-176, seven problems found while recording the demo

Design: `.agent-rfc/designs/demo-findings.md`. Levers: `docs/review-levers.md`. Two commits: the screens
(PB-170, PB-173, PB-174), then the API (PB-171, PB-172, PB-175, PB-176).

# Commit 1 — the screens

Red first, on `9de006a` with only the new tests: 11 of the 12 unit tests failed. In the browser the pinned
column covered 143.9 px of the next one at 760 px, and the lowest contrast in dark mode was 1.18 to 1. The
editable diagram in light mode passed, as the design expects. The Next.js 16.2.9 guides read:
`01-app/01-getting-started/03-layouts-and-pages.md` (linking) and `11-css.md`.

## Pass 1 — findings: 3

Scope: by reading and running — the diff, the two new test files, against all seven groups.

1. **`test-that-cannot-fail`: the unit test of the step paths skipped a page it should read.** It compared
   `currentStep` with the step list by name, and `streams/[streamId]` still uses the old name `streams`.
   It now resolves the name the way the header does and checks every page that names a step.
2. **`test-that-cannot-fail`: the read-only diagram was looked for on a button no screen shows.** The Steps
   view is mounted without its diagram toggle. The test now reads the diagram as a stakeholder, who gets the
   read-only one, and first asserts that the consultant's is not read-only.
3. **`docs-match-behaviour`: `handoff.md` still listed the path as a defect nobody owns.** Removed.

One dark-mode run failed with 1.24 to 1 on the first start of the dev server after the colour was added, and
no run since has (three in a row, then the full suite). The page was right when looked at. The likely cause is
a stylesheet the dev server had cached before the edit; it was not proven.

## Pass 2 — findings: 0

Scope: every new assertion and every changed source line, by mutation; and the siblings.

- 16 defects planted in the source, each fails a unit test. The 16 assertions of the unit file negated in
  turn, each fails. The 11 assertions of the browser file negated in turn, each fails on its own line.
  Baseline green before and after, sources unchanged by sha256.
- `grep-for-siblings`: no other cell is pinned beside another; `BpmnEditor` is the only component that draws a
  diagram, and both screens use it; all 16 pages that set a path go through the changed header.
- Not changed, and known: the paths of Current Flow and Data Model disagree on where the process item leads
  (PB-052).

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one colour token, one breadcrumb component; no new component.
Group 2 · Quality / safety            [x] checked — labels are rendered as text; no secret, no new input.
Group 3 · Architecture / hygiene      [x] checked — no package; the header decides what is hidden and tells the path so.
Group 4 · Process                     [x] checked — design approved first, tests red first. Not pushed.
Group 5 · Intuitive UI                [x] checked — the client's name is a link again on every page; the current page is marked for screen readers.
Group 6 · Signal integrity            [x] checked — the browser tests assert that they found the cells, lines and labels they measure.
Group 7 · Auth & session integrity    [x] checked — n/a, no request or role check changed.

Tests added:           readable-screens.test.ts (12), readable-screens.spec.ts (3)
Mutation-checked:      yes — see pass 2.
Fixtures re-pinned:    KG fixture rebuilt with the change staged.
KG query:              kg:668e6e8d48e1 (15 files; every one read)
Gates run:             2026-12-30 on 9de006a + this change.
                         web     npm test: 316 passed   tsc --noEmit: 0   lint: 14 errors, 8 warnings (ratchet 14)
                         e2e     --workers=1, both projects: 69 passed in 8.3 min
                         production build and its suite: 10 passed
                         API     not run for this commit, no Python file changed
                         burndown: MATCH
                         Not checked by CI.
```
