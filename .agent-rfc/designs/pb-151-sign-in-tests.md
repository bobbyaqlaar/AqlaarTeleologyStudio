---
status: active
scope:
  - apps/web/e2e/lib/keycloak.ts
  - apps/web/e2e/sso-required.spec.ts
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/review-levers.md
  - docs/manual-test-script.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-151 — the sign-in tests fail on their own mistakes

## Problem

The nine sign-in tests, run on `158a329` on 2026-12-27. The records show no
earlier `sso-required` run since S14, whose comment says it could not be run. On the Keycloak container of 2026-11-21: 3 passed, 6 failed. On one
made from the current realm file: 5 passed, 4 failed. Four causes:

1. **The container was older than the realm.** It was created two days before
   `5d2dabf` added the audience mapper, and Keycloak does not re-import a realm
   it has, so the API answered 401, `Token is missing the "aud" claim`. The
   owner recreated it. Nothing to fix in code; the manual script should say it.
2. **`loginViaKeycloak` decides before the page has.** It asks `isVisible()`,
   which does not wait, right after `goto`. In required mode the prompt is not
   drawn yet, so it takes the other branch and waits for a role button that mode
   never shows, until the test times out. Three tests.
3. **One test gives the engagement and its client the same text.** Both are
   `Signal ${Date.now()}`, normally read in the same millisecond, so
   `getByText(uniqueClient)` matches twice. Hidden behind 2.
4. **One test wants the list's wording on a deep link.** `/engagements/<id>/…`
   is answered by `app/engagements/[id]/error.tsx`, which says "Sign in
   required"; "Sign in to see engagements" is the list's.

## Approach

Test files only.

1. **Wait for either way in, then choose.** One `expect(prompt.or(roleButton))`
   before the existing `if`. It uses the config's default wait, `UI_SETTLE`; no
   budget is added or raised.
2. **Two names that cannot contain each other:** `Signal engagement <stamp>`
   and `Signal client <stamp>`, from one timestamp.
3. **Expect "Sign in required"** on the deep link, and replace the comment that
   says the spec cannot be run.
4. **The manual script says how to refresh an old Keycloak container.**

Filed, not fixed: **PB-152**. That deep link is served with HTTP 500, and in a
production build Next.js redacts the server error that `error.tsx` sorts by, so
the prompt may not appear at all (`engagement-error-kind.ts`, KNOWN LIMIT). The
suite runs the dev server, where nothing is redacted, and cannot see it.

## Pillars

- P1 applies — scope above; written before the edit.
- P2 applies — one wait in the existing helper; no new helper and no package.
- P3 n/a — test code only.
- P4 applies — the four tests are red before; each fix is reverted to see its own test fail again.
- P7 applies — no `any`; `tsc` and lint run.
- P8 n/a — emits no telemetry.
- P9 n/a — no orchestration.
- P10 n/a — calls no model; the suite runs on the PB-129 stub.
- P11 n/a — reads this repo's own pages and the local dev Keycloak.
- P12 applies — passwords still come from `requiredSecret`; none is written or printed.
- P13 applies — no assertion is dropped; the deep-link text becomes the one the page shows, beside the two checks that stay.
- P14 applies — the knowledge graph fixture is rebuilt.
- P15 applies — a page that shows neither way in now fails on that line, not as a five-minute timeout on a button.
- P16 n/a — no fallback or repair step.

## Deviations

none

## Dependencies

none

## Levers

- `ambiguous-signals` — "not visible yet" was read as "not there".
- `fixture-truth` — a "unique" value has to be unique on the page.
- `docs-match-behaviour` — the comment, the E2E row and the handoff say what runs.
