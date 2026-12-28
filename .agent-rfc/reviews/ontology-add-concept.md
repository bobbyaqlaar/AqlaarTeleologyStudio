# Review — ontology-add-concept (plan S16)

Design: `.agent-rfc/designs/ontology-add-concept.md`

**Files:** `ontology_router.py`, `fuseki_client.py`, `models.py`,
`solutions_router.py` (one helper made public), `shacl_validate.py`, `shapes.ttl`,
one new API test file; the ontology workspace, tree and class panel, two new
components, `lib/ontology/concept-form.ts`, `ontology-service.ts`, their tests, one
new browser spec; docs, `handoff.md`, the knowledge-graph fixture. All in scope.

## Measurements

- **Before**, on `8e17820`: `POST …/classes` 405; "Save concept" 400 on every save,
  since the first commit; a bare 500 when Fuseki is down; the engagement's own
  functions always refused; 0 shared concept names in 65 templates.
- **Red first:** 30 of 30 new API tests failed before the code (2 were added later).
  The web unit tests failed on the missing module. The browser spec was written
  after the screen, so mutations are its proof, not a red run.
- **Cost of an add:** 0.9 to 1.5 s on a quiet machine; 9 requests to Fuseki became 4.
  With another session's tests running (load 19) the first add on a new engagement
  took over 8 s and the "taking longer than usual" notice showed.
- **Probed through the route:** `\u0022` and `\U00000022` typed in a name are stored
  as text; a consultant who is not on the engagement gets 404.
- **Mutations**, sha256 checked on restore: API 34 and web unit 17 in private copies,
  browser 28 in place. All fail now but one, which changes nothing: see Pass 1.
- **Seen in a browser** at 1280 x 900 and 390 x 844.
- **Not measured:** a real model (the browser suite uses the stub); CI, which starts
  no job (billing).
- **Knowledge graph impact:** `kg:fb2dee059c4c`, 35 files: the ontology page, the
  other readers of `ontology-service.ts`, and the routers that share `fuseki_client.py`.
  The stricter `_iri` reaches those routers; the full API suite passes.

## Pass 1 — findings: 6

1. **`failure-is-not-a-result`: a rename that did not land answered 200.** The row
   read back is now compared; 409 otherwise. Tested.
2. **`intuitive-journey`: changing role with a form open trapped the person on the
   page**, because unsaved text they may not save still held the links. Only text the
   role can save counts now. Tested in the browser.
3. **`keyboard-and-screen-reader-operable`: the answer scrolled into view on every
   render.** It now does so once per answer.
4. **`test-that-cannot-fail`: "no owner" could be `null` in the form** and no test
   noticed. The unit test now states both fields.
5. **`test-that-cannot-fail`: the unknown-process test read only the status.** It now
   reads the reason. Removing the route's check still changes nothing, because
   loading a template refuses the same name with the same reply; with both checks
   removed the test fails (404).
6. **`no-redundant-artifacts`: a space-collapsing step in SPARQL and an extra escape
   repeated what the route does.** Removed.

## Pass 2 — findings: 0

Scope: the whole diff after those fixes, code, tests and docs, all seven groups.

Declared, not fixed:

- A template loaded later, and a switched-off process, are not compared by name.
- A concept cannot be removed (PB-156), and Fuseki keeps the data model in memory
  (PB-155, the owner's next slice).
- A save that sends only the name writes the owner back as it was just read, so an
  owner changed in the same instant by someone else could be lost.
- A name holding half of a surrogate pair, which only hand-made JSON can send, is a
  500 with nothing stored.
- Adding a concept writes no audit event (PB-081).

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one SHACL path, extended; one field component for both forms; usable_streams shared.
Group 2 · Quality / safety            [x] checked — name check inside the write, raced with 4 threads; every URI and name guarded before SPARQL.
Group 3 · Architecture / hygiene      [x] checked — no package, no migration; PB-155 and PB-156 filed.
Group 4 · Process                     [x] checked — owner's answers in the design; design first; staged by explicit path; not pushed.
Group 5 · Intuitive UI                [x] checked — read in the browser at two sizes; answers stand under the button; no double submit.
Group 6 · Signal integrity            [x] checked — created, refused, name taken and unavailable are four different answers.
Group 7 · Auth & session integrity    [x] checked — stakeholder 403, outsider 404; no session code touched.

Tests added:           test_ontology_add_class.py (+32), ontology-service.test.ts (+2), concept-form.test.ts (+3), ontology-add-concept.spec.ts (+7)
Mutation-checked:      yes — 79; 78 fail, 1 is equivalent (Pass 1, finding 5).
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-28 on 8e17820 + this change.
                         API     630 passed, 1 skipped (598 before); "LIVE OLLAMA TEST: NOT RUN"
                         web     npm test: 294 passed (289 before)
                         ingest  18 passed
                         tsc --noEmit: 0   lint: 14 errors, 9 warnings (ratchet 14)   next build: exit 0
                         ruff 0.15.20  check: All checks passed!   format --check: 192 files already formatted
                         e2e     --workers=1, both projects: 47 passed in 13.5 min (40 before), Fuseki restarted first
                         Not checked by CI.
```
