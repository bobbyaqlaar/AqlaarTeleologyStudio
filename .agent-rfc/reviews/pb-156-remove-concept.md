# Review — PB-156, removing a business concept

Design: `.agent-rfc/designs/pb-156-remove-concept.md`. Levers: `docs/review-levers.md`.
Knowledge graph: `kg:57354186203f`, 148 files.

## Pass 1 — findings: 4

Scope: the code and test diff, every reader and writer of a concept's URI, and the mutation runs.

1. **`test-that-cannot-fail`: the bad-URI test passed with the check removed.** The injected text was
   not valid SPARQL, so it failed anyway. The test now asserts the answer "Invalid URI".
2. **`no-redundant-artifacts`: a line that cleared the typed draft did nothing.** The draft is keyed by the URI, so
   it goes with the concept. Removed; the browser test still pins that nothing holds the page.
3. **`test-the-contract`: nothing pinned that a removed concept leaves the AI suggestions.** Test added.
4. **`backlog-discipline`: two first visits to a new engagement at once, and one fails.** Reading the
   goals or the process inserts the missing rows, and the two inserts collide. Not from this change:
   filed as PB-164.

## Pass 2 — findings: 1

Scope: the whole diff read again (code, tests, docs), against all seven groups. tsc 0, lint 14 errors
(ratchet 14), burndown MATCH.

1. **`docs-match-behaviour`: `docs/review-levers.md` called 716 API and 301 unit tests "measured".**
   They were the expected totals; no full run had finished. Both rows are back to the last measured
   numbers and say the PB-156 run is pending.

Checked and not a finding: the step check reads only `id="…"` with double quotes. The stored process is
written by the editor's `saveXML` or by the server, and both use double quotes.

## Pass 3 — findings: 0

Scope: the whole final diff, code, tests and docs, all seven groups, after the full runs.

The first full browser run had 61 passed and 3 failed (`consultant-parallel-discovery`, `demo-script`,
and "leaving the page saves both forms"). The lid was closed on battery: each of the three took about an
hour, across a sleep. Run again in full with the machine awake: 64 passed. No code changed in between.

Declared, not fixed:

- Postgres and Fuseki share no transaction, so a variable or connector field typed during a removal can
  keep the URI of a concept that is gone.
- AI solution options do not block a removal. They keep the concept's name as text.
- No audit event is written for a removal (PB-081, as for adding).
- A seed whose thesaurus mapping is gone blocks until it is mapped again and demoted; the answer says so.
- After "already removed" by someone else, an AI suggestion for that concept can stay listed until the
  next draft. Accepting it writes nothing.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — four link writers share one guarded insert; existing Dialog and answer view.
Group 2 · Quality / safety            [x] checked — the URI passes `_iri`, dead ids are escaped, the check is inside the delete.
Group 3 · Architecture / hygiene      [x] checked — no package, table or migration; `clear_bpmn_link`, now unused, removed; specs, manual and test script updated.
Group 4 · Process                     [x] checked — design first, API and unit tests red first, browser tests proven by mutation; not pushed.
Group 5 · Intuitive UI                [x] checked — asks first; the refusal names each link and how to take it off; seen at 1280 and 390 px.
Group 6 · Signal integrity            [x] checked — removed, in use, came with the process, already gone and unavailable are five answers.
Group 7 · Auth & session integrity    [x] checked — consultants only, 403 on the server; an outsider gets 404.

Tests added:           test_ontology_add_class.py (+25), concept-form.test.ts (+1), ontology-add-concept.spec.ts (+3)
Mutation-checked:      yes — 58 (32 API, 19 browser, 7 unit). 56 failed a test at once; one led to a stronger test, which then failed; one showed a redundant line, removed. Baselines green, sha256 restored.
Fixtures re-pinned:    KG fixture rebuilt when the change is staged.
Gates run:             2026-12-29 on 47a641b + this change.
                         API     716 passed, 2 skipped (691 and 2 before), three shards; "LIVE OLLAMA TEST: NOT RUN", "RESTART TEST NOT RUN"
                         web     npm test: 301 passed (300 before)
                         tsc --noEmit: 0   lint: 14 errors, 8 warnings (ratchet 14)
                         production build: ok, with test:e2e:production 10 passed
                         ruff 0.15.20  check: All checks passed!   format --check: ok
                         e2e     --workers=1, both projects: 64 passed in 7.4 min (61 before), Fuseki restarted first.
                         burndown: MATCH
                         Not checked by CI.
```
