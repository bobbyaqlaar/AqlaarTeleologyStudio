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
Group 5 · Intuitive UI                [x] checked
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — no new session channel; consultant gate unchanged

Tests added:           services/api/tests/test_step1_scope_directory.py
Mutation-checked:      not run — 409 and slug rejection asserted directly
Fixtures re-pinned:    n/a — no golden eval fixture
Gates run:             pytest steps 1–6: 30 pass. npm test: 112 pass. Browser: eng-66d8348d Step 1.
```
