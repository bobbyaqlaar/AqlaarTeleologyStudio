# Review — pb-048-participant-scope

Design: `.agent-rfc/designs/pb-048-participant-scope.md`

**Files:** `services/api/audit.py`, `services/api/membership.py`, `services/api/tests/test_membership.py`, `services/api/tests/test_agents_bpmn_edit_endpoints.py`, `apps/web/lib/auth/session.ts`, `apps/web/lib/context/role-context.tsx`, `apps/web/lib/auth/scoped-edit.ts`, `apps/web/components/shell/participant-scope.tsx`, `apps/web/app/engagements/[id]/layout.tsx`, `apps/web/components/review/review-queue-table.tsx`, `apps/web/components/teleology/teleology-workspace.tsx`

## Pass 1 — findings: 0

- `untrusted-headers-are-not-a-session` — OK. `build_actor` drops `X-OTS-Function-Units`. `get_actor` copies only the list the engagement gate stored. The web client no longer sends that header.
- `channel-precedence` — OK. A stakeholder whose participant record says `sales` can comment on `sales` while the header says `finance`. The same header does not make a `finance` comment succeed. That request is 403 `Outside function-unit scope`. The bearer or demo identity still supplies the user id and the coarse role.
- `declared-vs-enforced` — OK. The units written by the participant API are the units `assert_member` returns, and the gate stores them before the route actor is built. A request with no engagement id stores an empty list.
- `ambiguous-signals` — OK. An empty list is no units on this engagement. Consultant edit-all does not consult the list. The role context starts empty. A failed or missing engagement load clears it. It does not keep the previous page's units.
- `guards-must-be-able-to-fail` — OK. The membership 404 still happens before the units are stored. A missing bearer in required mode is still 401. Administrator is not given units by this slice.

The engagement page sets the client scope from the matching participant after load, so the first paint has an empty list. There is still no screen that edits those units. The participant API from PB-047 is the write.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one gate stores the units the actor reads
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] checked — scope follows the open engagement; no finance/operations default
Group 6 · Signal integrity            [x] checked — empty scope is no grant
Group 7 · Auth & session integrity    [x] checked — header is not the scope
```

Gates run: `pytest services/api/tests` (207 passed). `pytest` on the membership, BPMN-edit, and SSO files (11 passed). `npm test` in `apps/web` (113 passed). `ruff check` on the touched Python passed.
