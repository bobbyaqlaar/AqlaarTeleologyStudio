---
status: active
scope:
  - services/api/db_models.py
  - services/api/migrations/versions/**
  - services/api/membership.py
  - services/api/audit.py
  - services/api/engagements_router.py
  - services/api/comments_router.py
  - services/api/process_model_router.py
  - services/api/export_router.py
  - services/api/tests/**
  - apps/web/app/engagements/[id]/people/**
  - apps/web/app/engagements/[id]/layout.tsx
  - apps/web/components/people/**
  - apps/web/components/settings/settings-governance-workspace.tsx
  - apps/web/components/shell/participant-scope.tsx
  - apps/web/components/shell/role-switcher.tsx
  - apps/web/components/engagements/engagement-list.tsx
  - apps/web/components/engagements/engagement-card.tsx
  - apps/web/lib/context/role-context.tsx
  - apps/web/lib/auth/**
  - apps/web/lib/people/**
  - apps/web/lib/services/engagement-service.ts
  - apps/web/lib/types/index.ts
  - apps/web/e2e/**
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
# PB-139 — a consultant manages an engagement's people on screen

## Problem

Creation puts only the creator on an engagement and no screen adds anyone else, so a
stakeholder sees Approve and gets "Engagement not found".

Measured 2026-12-28 on `8faf320`, through the real routers on a throwaway database:

- **a.** `DELETE` of the only consultant answers 200 when a stakeholder is left. `POST`
  of the only consultant as a stakeholder answers 200.
- **b.** `POST` on an existing person replaces name, role and units with a plain 200.
  `no-such-unit` and a blank `userId` are both stored.
- **c.** 12 adds at once: 12 answers of 200, **3** people stored.
- **d. The recorded role is only a label.** A person recorded as a stakeholder, with a
  consultant sign-in, still added people. Demoting takes nothing away.
- **e.** Creating an engagement checks no role, so a stakeholder's own engagement has
  no consultant from its first second.
- **f. Nobody can know a userId.** Under SSO it is the token's `sub`, a random UUID no
  screen shows. The realm file sets none, so a recreated Keycloak container issues new
  ones.
- **g.** The page reads a person's units once per engagement. A change is not seen until
  a full reload, and switching the demo role keeps the previous person's units.

## Owner's decisions, 2026-12-28

1. Its own page, `/engagements/[id]/people`, linked from Settings & Governance.
2. Pick from people who have signed in; the API remembers them.
3. The last consultant cannot be removed or demoted. Otherwise people may remove or
   demote themselves, after a warning. Only consultants create engagements.
4. On an engagement the lower of the sign-in role and the recorded role applies.

## Approach

**Who has signed in.** New table `people`: id, name, username, sign-in role, whether a
token proved it, last seen. No email. `GET /engagements`, where sign-in lands, upserts
the caller. A failed upsert is logged and the list is still served. A row a token proved
is never overwritten by demo headers. `GET /engagements/{id}/people` is for consultants
on the engagement: a search in the database, 50 at most with the full count, without
those already on it and without administrators, who cannot take part yet (PB-080).

**Three writes, three meanings**, all answering the engagement:

- `POST …/participants` **adds**. Already on it: 409. Never signed in: 409.
- `PUT …/participants/{id}` **changes** name, role and units. It carries the record the
  editor was opened on; a different stored record is 409, so a second editor is told and
  nothing is lost silently. Not on it: 404.
- `DELETE …/participants/{id}` removes.

Shared rules: units must be in the engagement's directory (422) and are de-duplicated;
a name is 1 to 120 characters after trimming; `consultant` needs a consultant sign-in
(409), because the screen can never raise anyone.

**The lock.** Each write locks the engagement row (`with_for_update`, as `initiatives`
does), then checks again that the caller is a consultant on it: two consultants removing
each other both passed the gate before either wrote. `PATCH …/config` takes the same
lock, so a function cannot leave the directory while someone is being given it.

**Never without a consultant.** One function decides, after the change and under the
lock: someone recorded as consultant must remain who is either the caller, whose role
the request proved, or known to `people` as a consultant sign-in. Otherwise 409.
**Limit:** it cannot see a role changed in Keycloak later, or a person who leaves.

**The lower role wins.** `membership.engagement_role(sign_in, recorded)` turns a
consultant recorded as a stakeholder into a stakeholder, and changes nothing else. The
gate stores the recorded role beside the units and `get_actor` applies it, so every
route with an engagement id has it. Three routes name a child instead (comment resolve,
actor delete, method delete): `require_member_engagement` returns the caller as they are
on that engagement and they check that. A record with no role limits nothing; all 2,747
stored records have one.

**On screen.** A list for everyone on the engagement: name, "you", role, units.
Consultants also get Add, Edit and Remove. One dialog adds and edits, from the app's
`Dialog`, `Input`, `Label`, `Button` and the checkbox style in Prepare the session.
Units come from `resolveEnterpriseFunctions`. The one consultant left has the reason in
place of the control. Success and failure are said beside the controls.

- **saved** names the person. **refused** shows the API's reason, dialog open, entries
  kept. **not on this engagement** is a reload answering 404. **unavailable** says it
  cannot tell whether the change was saved, and to check the list.
- After a 409 the list is read again and the next Save compares with the new record.

**Removing asks first**: they lose access at once; their comments, approvals and audit
entries stay under their name; they can be added again. Those rows already hold the name,
and an approval that vanished with its author would rewrite the record. Removing or
demoting yourself says that only another consultant can undo it.

**When a change takes effect.** In the API, on the next request. In an open app, on the
next page or when the window regains focus: `ParticipantScope` reads again then, keeps
the last answer if a read fails, and clears it on 404 and on leaving the engagement. The
People page rereads its list on focus too, unless a dialog is open.

**Controls that would refuse.** `role` in the role context becomes the effective role;
`signInRole` is what the switcher shows and the demo headers send. "New engagement" is
for consultants. Delete on an engagement card follows the role on that engagement.

**Audit:** `participant.added`, `.changed` (from and to), `.removed`, in the same commit.

**The PDF.** Names were interpreted as markup by the exporter. Now that a screen writes
them, that line escapes them. The other lines are filed, not fixed here.

Not here: email invitations, creating Keycloak users, PB-156, PB-105, removing people
from `people` (filed), PB-080.

## Pillars

- P1 applies — scope above; design before code; owner's four answers recorded.
- P2 applies — no package. Reuses the gate, `with_for_update`, `_resolve_enterprise_functions`, the app's components. One new table, because nothing stores who signed in.
- P3 gap — PB-103. No new span, as in the sibling routers.
- P4 applies — `test_participants.py`, unit tests for the pure rules, browser specs in both projects; red first; every new assertion mutated.
- P7 applies — Pydantic V2 models; handlers `async` with the database in `asyncio.to_thread`; no `any`; `use client` on client components; the installed Next guide read.
- P8 n/a — no telemetry contract change; writes are in the audit trail.
- P9 n/a — no worker.
- P10 n/a — no model call.
- P11 applies — names, search text and demo headers are untrusted: length-checked, bound as parameters, LIKE wildcards escaped, escaped in the PDF.
- P12 applies — no secret. Test passwords come from the environment. No email is stored.
- P13 applies — no baseline raised; tests that relied on silent replace or unknown ids change because the rule changed.
- P14 applies — knowledge graph rebuilt. No other baseline holds these.
- P15 applies — saved, refused, not on this engagement and unavailable are four results; "nobody has signed in" and "no match" are two; a record without a role is documented.
- P16 applies — a failed sign-in upsert does not take the list down; a failed scope read keeps the last answer; a failed write changes nothing and keeps the text.

## Deviations

none

## Dependencies

none

## Levers

- `declared-vs-enforced` — the recorded role is enforced, not only shown.
- `consistent-auth-gates` — the three child-id routes apply the same role.
- `out-of-order-and-repeated`, `lock-what-you-decide-on` — row lock, re-check, `expected`.
- `identity-not-label` — records bind to the id; the name is only shown.
- `channel-precedence` — a token-proved person is not overwritten by headers.
- `bounded-by-default` — people are searched and counted in the database.
- `irreversible-needs-confirmation`, `no-double-submit`, `failure-is-not-a-result`, `denied-vs-missing`, `keyboard-and-screen-reader-operable`, `works-at-real-viewport-sizes` — the screen.

From AgentSmith's `docs/build-loop-playbook.md` (`2b757df`), at the owner's word during
the build:

- `split-by-measured-cost` — the API suite is sharded by each file's measured time.
- `narrow-locally-broad-in-ci` — only the touched tests run while building. CI is blocked
  by billing, so the one broad run is local, after the last change.
- `dont-redo-finished-work` — a pass is reused only for the tree it ran on.
- `rebuild-dont-add` — the knowledge graph is rebuilt in the commit that changes its inputs.
- `debt-ratchet` — lint stays at its baseline of 14; `tsc` at 0.
