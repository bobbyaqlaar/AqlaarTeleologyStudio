---
status: active
scope:
  - services/api/engagements_router.py
  - services/api/membership.py
  - services/api/db_models.py
  - services/api/tests/test_participants.py
  - apps/web/components/people/person-dialog.tsx
  - apps/web/lib/people/**
  - apps/web/lib/services/engagement-service.ts
  - apps/web/e2e/people.spec.ts
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/SPECS.md
  - docs/UserManual.md
  - docs/manual-test-script.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-160 — the picker hides people who have not signed in for 12 months

## Problem

`people` keeps everyone who ever signed in, and the picker on the People screen offers
all of them, so someone who left years ago can still be picked.

Read in the code on `8f08b72`:

- **a.** `GET /engagements/{id}/people` filters on role, on "not on this engagement" and
  on the search. Nothing looks at `last_seen_at`.
- **b. An active person would be hidden.** `last_seen_at` is written by one route,
  `GET /engagements`, the engagement list. Signing in from a saved link to an engagement
  returns to that link (`role-context.tsx`, `beginLogin(pathname)`), not to the list. A
  person who always works that way is never recorded again.
- **c.** On an engagement `get_actor` lowers the role to the recorded one. Recording that
  actor would store a consultant as a stakeholder, and the rule that a consultant must
  remain reads that column.

## Owner's decision, 2026-12-28

A person who has not signed in for 12 months is hidden from the picker and comes back on
their next sign-in. The row is kept.

## Approach

**The picker only.** `list_people` adds `last_seen_at >= now - PICKER_WINDOW` to the
query both the list and the count come from. `PICKER_WINDOW` is 366 days: 12 months, and
never a day early across a leap year. Nothing else reads the window. In particular these
do not change, and a test holds each one:

- someone already on an engagement stays on its list, keeps access, can be changed;
- the rule that a consultant must remain still counts a long-absent consultant;
- `POST …/participants` still accepts a hidden person. The owner decided what the picker
  offers, not who may be added, and someone picked just before the limit is not refused.

**Seen on an engagement page too.** `GET /engagements/{id}`, which every engagement page
reads on opening and again on window focus, records the caller as `GET /engagements` does.
It records the **sign-in** identity (`actor_from_request`), not the route's actor, because
of (c). One more upsert on the primary key per read, and a failure is logged and the
engagement is still served, both as on the list.

**Limit:** someone who signs in from a link to an engagement they are not on gets 404
before the handler, and is recorded when they next open the engagement list. The screen and
the manual already say to open the list once.

**People known only from demo headers** (`verified` false) need no rule of their own.
Checked: `last_seen_at` moves only when `build_actor` accepts the caller, and with
`OTS_AUTH_MODE=required` it refuses anyone without a token. So their date stops on the
day sign-in becomes required, and they leave the picker within 12 months of it. Until
then they are offered. Hiding them on that day would be a new rule for the owner.

**On screen.** Three sentences in the picker claimed "who have signed in" and "Nobody else
has signed in yet", which is false once people are hidden. Each now names the 12 months.
The API's constant and that text are two copies in two languages, so a unit test reads both.

No migration: the column exists, and `now_iso()` always writes UTC in one format, so the
strings order as times.

Not here: who may delete a person, PB-080, PB-157.

## Pillars

- P1 applies — scope above; design before code; the owner's decision recorded.
- P2 applies — one condition in an existing query, one call to the existing `record_sign_in`. No package, table or migration.
- P3 gap — PB-103. No new route and no new span, as in PB-139.
- P4 applies — `test_participants.py`, a unit test for the text, a browser test for the sentences; red first; every new assertion mutated.
- P7 applies — handlers stay `async` with the database in `asyncio.to_thread`; no `any`; `person-dialog.tsx` is already `use client`.
- P8 n/a — no telemetry contract change.
- P9 n/a — no worker.
- P10 n/a — no model call.
- P11 applies — the cutoff is computed on the server and bound as a parameter; identity still comes from `build_actor` only.
- P12 n/a — no credential touched.
- P13 applies — nothing is weakened: no baseline, budget or existing assertion changes.
- P14 applies — knowledge graph rebuilt. No other baseline holds these.
- P15 applies — "nobody in the last 12 months" and "no match" are two sentences, and neither says that nobody has ever signed in.
- P16 applies — a failed upsert on the engagement read is logged and the engagement is still served.

## Deviations

none

## Dependencies

none

## Levers

- `ambiguous-signals`, `aggregates-name-their-scope` — the count and the empty states name the 12 months.
- `docs-match-behaviour` — "Sign-in lands here" was not true for a saved link.
- `grep-for-siblings` — every reader of `people` was checked: the picker, add, the consultant rule.
- `pin-unremovable-duplicates` — a unit test reads the API's window and the screen's text.
- `channel-precedence` — the upsert still refuses demo headers over a person a token proved.
- `declared-vs-enforced` — the window is applied in the query, so the count agrees with the list.
- Build loop, from AgentSmith's `docs/build-loop-playbook.md` on `origin/main`: `split-by-measured-cost`
  (API shards), `narrow-locally-broad-in-ci` (one broad local run, since CI is blocked),
  `rebuild-dont-add` (knowledge graph), `dont-redo-finished-work`, `debt-ratchet`.
