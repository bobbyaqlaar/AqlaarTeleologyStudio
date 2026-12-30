# Review — wizard-step1-scope-directory

Design: `.agent-rfc/designs/wizard-step1-scope-directory.md`

**Files:** wizard shell (`app-shell`, `app-header`, `engagement-stepper`, `wizard-footer`), Step 1 scope directory, settings surface, `engagements_router`, `stream_ids`, `profiles`, `audit`, `db_models` (engagement columns in this pass; template pack tables in the same file are the template slice), step 1 migration, shell/nav unit tests.

## Pass 1 — findings: 0

- `test-the-contract` — OK. `services/api/tests/test_step1_scope_directory.py` is in the 30 passing step tests: native auto-load drops demo names, copied vs custom BPMN, function rename/add/delete with 409 when in use, invalid copied vertical and custom slug rejected, progress exposes 7 wizard flags.
- `declared-vs-enforced` — OK. The 409 in-use guard is an API assertion, not only a disabled button.
- `no-redundant-artifacts` — OK. `app-sidebar.tsx`, `function-unit-legend.tsx`, and `stream-grid.tsx` are deleted in this tree.
- `intuitive-journey` — OK. Opened `eng-66d8348d` `/streams`. Heading "Step 1 · Scope & Enterprise Directory". Matrix radios, Claims Intake custom process, function directory, Continue to Current Flow. No sidebar.
- `works-at-real-viewport-sizes` — OK. The shell is `h-dvh` and `main` scrolls. The footer is outside that scrollport, so a sticky footer does not cover the page. Checked on the initiatives screen (footer top equals main bottom). Step 1 hides the shell footer and renders its own at the end of the directory.
- `ambiguous-signals` — OK. PB-047 (who may open an engagement) stays deferred in the design. This pass does not treat the open participant list as a Step 1 success.
- `failure-mode-visibility` — OK for the handler the gate rejected. Delete now logs a Fuseki clear failure. It still does not clear seed graphs or custom-process graphs. That remains PB-064. The log is not a claim that the clear succeeded.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] gap — Pass 1 walked two of nine levers; see the Group 5 split below
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — no new session channel; consultant gate unchanged

Tests added:           services/api/tests/test_step1_scope_directory.py
Mutation-checked:      not run — 409 and slug rejection asserted directly
Fixtures re-pinned:    n/a — no golden eval fixture
Gates run:             pytest steps 1–6: 30 pass. npm test: 112 pass. Browser: eng-66d8348d Step 1.
```

**Group 5, split (2026-12-09, plan S14 / F12).** `[x] checked` said nothing
about which of Group 5's nine levers were exercised. AgentSmith's
`validation-checklist.md` Step 2.4 requires that an unwalked lever and a
satisfied one not read the same way, and names three that this repo's tooling
cannot walk. No pass's finding count is changed by this edit.

- Walked on the rendered screen, Pass 1 `:12` — `intuitive-journey`.
  `eng-66d8348d` `/streams`: Step 1 heading, matrix radios, the Claims Intake
  custom process, the function directory, Continue to Current Flow.
- Walked by hand measurement, one viewport, Pass 1 `:13` —
  `works-at-real-viewport-sizes`. `h-dvh` shell, scrolling `main`, the footer
  outside that scrollport, measured on the initiatives screen. No second size is
  recorded, so this is one reading, not a range.
- Not walked, and not claimed: `failure-is-not-a-result`,
  `irreversible-needs-confirmation` (Step 1 carries the engagement delete path),
  `no-double-submit`, `denied-vs-missing`, `stale-data-is-labelled`.
- Not walkable from this repo's tooling (Step 2.4):
  `keyboard-and-screen-reader-operable`, `works-at-real-viewport-sizes` and
  `matches-the-existing-component-language` are hand checks here, not gates.
  The trigger that would bring someone back to them is the first gate that
  drives a browser; today none does — `docs/review-levers.md` § Repo gates,
  E2E row.

## Pass 2 — findings: 0

Scope: PB-105 against this design, by reading the change in the twelve web files and `engagements_router.py`. The sign-off above is for this design's own work and is not repeated.

`WORKFLOW_STEPS` is still the one source of the seven steps. Step 7 has the name this design gave it, "Sign-Off & Handoff". Its address is now `/handoff`; the `/review` in the design is history and redirects. The page keeps `AppShell`, the function directory and the footer.

Run for this pass on 2026-12-30: 16 API test files that guard these designs, 185 passed; ruff 0.15.20 check and format clean; `npm test` 304 passed, `tsc --noEmit` 0. The browser suite was not rerun for this pass; PB-105's own run was 66 passed. Not checked by CI.
