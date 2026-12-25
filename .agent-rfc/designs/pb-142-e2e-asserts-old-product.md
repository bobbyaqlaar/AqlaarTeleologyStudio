---
status: active
scope:
  - apps/web/e2e/lib/api.ts
  - apps/web/e2e/lib/demo-recording-flow.ts
  - apps/web/e2e/p0-scope-gates.spec.ts
  - apps/web/e2e/reality-scoped-edit.spec.ts
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/review-levers.md
  - docs/manual-test-script.md
  - docs/UserManual.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-142 — four e2e specs assert what the product no longer does

## Problem

Measured on `146cc00`, `--project=chromium --workers=1`: 4 passed, 4 failed.

1. **The stepper count.** `demo-recording-flow.ts:379` wants 4 ticks and finds
   2. `get_progress` (`services/api/engagements_router.py:967`) ticks steps 2–5
   only when **every** loaded stream is covered. Creating an engagement loads
   five; the journey covers O2C alone. Scope and Initiatives are the two steps
   that need no per-stream coverage. The `4` is from 2026-07-11.
2. **The stakeholder is not a participant.** Since PB-047 the membership gate
   answers 404 to anyone not on the participant record, and creation writes only
   the creator. No screen adds a participant (PB-139). Three places assume
   otherwise: the shared journey's approval, `p0-scope-gates.spec.ts` and
   `reality-scoped-edit.spec.ts`.
3. **Behind 2, read in the code.** `reality-scoped-edit` sends
   `X-OTS-Function-Units`, which `build_actor` has ignored since PB-048, so its
   "without sales" half would run with whatever scope the participant holds. And
   its cleanup deletes as `user-consultant-1`, while the UI created the
   engagement as `user-consultant`: a 404 nobody asserts, so the engagement stays.

What lies past the approval (PDF, audit trail) has never been measured.

## Approach

Test files only. No product change.

1. **Assert which steps are ticked, not how many.** The journey expects the
   ticked steps to be exactly Scope and Initiatives, in order. That checks both
   directions: a step that should tick does, and a step finished for one stream
   out of five does not claim to be done. The two names are written in the test
   from what the journey did, not read from `/progress`, because an expectation
   taken from the API would agree with any wrong answer the API gave.
2. **`addParticipant` in `e2e/lib/api.ts`**, one helper for all three callers.
   It posts to `/participants` as a consultant on the engagement and asserts 200
   and that the reply holds that user with that role and those units.
3. **The journey adds the stakeholder just before the role switch**, with the id
   and name `defaultIdentityForRole("stakeholder")` gives, so the test cannot
   drift from what the switcher sends.
4. **`reality-scoped-edit` changes the record, not a header.** With `sales` and
   `finance`: the edit is 200 and retargeting to `operations` is 403. Then the
   record is replaced with `finance` only, and the edit that passed is 403. The
   ignored header goes from both specs.
5. **`deleteEngagement` in the same file, asserting 204**, used by the journeys
   that delete and by `reality-scoped-edit`, as the user who created the
   engagement. A cleanup that fails silently leaves rows on a shared database.
6. **The scripts a person follows get the same step.** `manual-test-script.md`
   § 4.7 approves as a stakeholder nobody added, so by hand it ends in the same
   404. It gains the API call. `UserManual.md` says the role switcher's units
   reach the API; that sentence is corrected. (Added during the review, before
   those edits.) `docs/DemoScript.md` has the same step but is gitignored, so it
   is reported to the owner, not edited.
7. **Then measure past the approval.** A failure there that comes from the same
   two causes is fixed here; anything else becomes a backlog row. Both steps passed on the first run, on
   assertions that could not fail for the right reason, so they now read the
   file (`%PDF-`) and the approval's own audit row with its actor.

Not here: the participant screen (PB-139); cleanup in the four passing specs that
never delete (my runs' engagements are removed by hand).

## Pillars

- P1 applies — scope above; written before the edit; paths checked with `pg._any(path, pg.design_scope(text))`.
- P2 applies — reuses `defaultIdentityForRole` and the existing `e2e/lib/api.ts`; two small helpers replace three would-be copies; no package.
- P3 n/a — test code only; no new execution path in the product.
- P4 applies — the four specs are red before and are the test; every new or changed assertion is mutated, sha256 before and after.
- P7 applies — no `any`; the Next Playwright guide (next@16.2.9) read.
- P8 n/a — emits no telemetry.
- P9 n/a — no orchestration.
- P10 n/a — calls no model; the suite runs on the PB-129 stub.
- P11 n/a — reads only this repo's own API replies.
- P12 n/a — touches no credential; the ids are the demo identities.
- P13 applies — the count of 4 becomes an exact list of names, which is stricter; no status expectation is relaxed; two cleanups gain an assertion.
- P14 applies — no baseline pins these files except the knowledge graph, which is rebuilt.
- P15 applies — a participant that was not added fails in `addParticipant` with the API's reply, not later as an unexplained 404.
- P16 n/a — no fallback or repair step.

## Deviations

none

## Dependencies

none

## Levers

- `fixture-truth` — the fixture (who is on the engagement) is made true through the API instead of assumed.
- `test-that-pins-a-defect` — the count pinned a rule the product dropped; the new list states the rule.
- `untrusted-headers-are-not-a-session` — scope comes from the record; the test stops sending a header that grants nothing.
- `failure-mode-visibility` — cleanup and participant writes assert their status.
- `no-copy-paste` — one helper each for adding a participant and deleting.
- `docs-match-behaviour` — E2E row, manual script § 7 and handoff carry the new reading.
