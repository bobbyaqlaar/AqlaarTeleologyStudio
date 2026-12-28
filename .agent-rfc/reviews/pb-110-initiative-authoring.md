# Review — pb-110-initiative-authoring

Design: `.agent-rfc/designs/pb-110-initiative-authoring.md`

**Files:** `solutions_router.py`, `agents_router.py`, `initiative_draft.py`,
`teleology_router.py` (one helper made public), `db_models.py`, one migration, one
new API test file; the four initiative components, `lib/initiatives/`,
`model-source.ts`, two services, the types and their tests, one new browser spec;
docs, `handoff.md`, the knowledge-graph fixture. All in scope.

## Measurements

- **Before**, on `35a5bb0`: `POST` 405, `PATCH` 404; one AI draft deleted a
  hand-written draft and a renamed one.
- **Red first:** the 23 new API tests all failed. Web unit: the new helper file did
  not exist, and the changed dialog and banner assertions failed. The browser spec
  was written after the screen, so mutations are its proof, not a red run.
- **Mutations**, in a private copy, sha256 checked on restore: API 33, web unit 13,
  browser 25. All fail now; two survived at first, see Pass 1.
- **Seen in a browser** at 1280 x 900 and 390 x 844: form, edit in place, answer
  on the card.
- **Not measured:** the migration's downgrade; a real model (the browser suite uses
  the stub); CI, which starts no job (billing).
- **Knowledge graph impact**, `kg:c36b16c3d46a`: 157 files, nearly all through
  `lib/types/index.ts` and `db_models.py`, which each gain one field. The readers of
  an initiative are the page, the review queue and the draft banner.
- No Next.js API is added; `useSaveOnLeave` (PB-149) is used as it is.

## Pass 1 — findings: 5

1. **`keyboard-and-screen-reader-operable`: a form opened without the focus.** It was
   drawn locked first, and a disabled field cannot take it. Fixed, asserted.
2. **`failure-is-not-a-result`: Save on an untouched new form just closed it.** It
   now says that a name is needed. Fixed, asserted.
3. **`test-that-cannot-fail`: nothing noticed the answer not being scrolled to.** The
   test now moves the card below five others.
4. **`one-verdict`: "at least one process" was checked twice in the API**, so removing
   either changed nothing. One check is left, with a plain message.
5. **`screens-tell-the-truth`: with one process, the panel said "1 processes" and
   drew a connecting line through the text.** Both fixed.

## Pass 2 — findings: 0

Scope: the whole diff after those fixes, all seven groups. Every action that
closes or replaces the form was read: draft, new, edit, process chip, link, Back,
discard. Both write routes check the role before the database. The other delete
of drafts, `bridge-gaps`, is on solution options, which nobody can edit.

Declared, not fixed:

- Accept, then return to draft, is not an edit: a redraft may replace that row.
- The name check covers drafts only. An accepted initiative's name can still be
  drafted again, as before this change.
- A process link's role and steps cannot be edited.
- The status route's 403 wording and its audit action stay with PB-061.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one normaliser, one function-directory check, the existing leave hook and banner.
Group 2 · Quality / safety            [x] checked — values validated in the API; stamp required; row locks tested from both sides.
Group 3 · Architecture / hygiene      [x] checked — one column, one migration; PB-110 archived.
Group 4 · Process                     [x] checked — owner's answers quoted in the design; design first; staged by explicit path; not pushed.
Group 5 · Intuitive UI                [x] checked — read in the browser at two sizes; the form is labelled and takes the focus.
Group 6 · Signal integrity            [x] checked — "left out" and "nothing to draft" are told apart; a refused save says why and keeps the text.
Group 7 · Auth & session integrity    [x] checked — consultants only, 403 for a stakeholder, 404 across engagements; no session code touched.

Tests added:           test_initiative_authoring.py (+23), initiative-form.test.ts (+4), model-source.test.ts (+1), initiative-authoring.spec.ts (+8)
Mutation-checked:      yes — 71, all fail now.
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-28 on 35a5bb0 + this change.
                         API     598 passed, 1 skipped (575 before); "LIVE OLLAMA TEST: NOT RUN"
                         web     npm test: 289 passed (284 before)
                         ingest  18 passed
                         tsc --noEmit: 0   lint: 14 errors, 10 warnings (ratchet 14)   next build: exit 0
                         ruff 0.15.20  check: All checks passed!   format --check: 191 files already formatted
                         e2e     --workers=1, both projects: 40 passed in 9.6 min (32 before), Fuseki restarted first
                         Not checked by CI.
```
