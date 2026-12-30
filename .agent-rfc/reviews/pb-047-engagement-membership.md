# Review — pb-047-engagement-membership

Design: `.agent-rfc/designs/pb-047-engagement-membership.md`

**Files:** `services/api/membership.py`, `services/api/engagements_router.py`, `services/api/export_router.py`, `services/api/process_router.py`, `services/api/gaps_router.py`, `services/api/comments_router.py`, `services/api/teleology_router.py`, `services/api/audit.py`, `services/api/connectors_router.py`, `services/api/agents_router.py`, `services/api/alignment_router.py`, `services/api/reality_router.py`, `services/api/solutions_router.py`, `services/api/ontology_router.py`, `services/api/process_model_router.py`, `services/api/db.py`, `services/api/tests/test_membership.py`, `services/api/tests/test_agents_bpmn_edit_endpoints.py`, `services/api/tests/test_sso_role.py`

## Pass 1 — findings: 0

- `consistent-auth-gates` — OK. Each engagement router depends on `gate_engagement_access`. Path `engagement_id`, query `engagementId`, and a JSON `engagementId` must be one id. Comment resolve, process-model actor delete, and method delete load the child row and use the same userId check. `profiles` has no engagement id and is not on the gate. `POST /api/v1/agents/run-due` still requires the cron secret and does not take an engagement id.
- `declared-vs-enforced` — OK. List uses the participant JSON. Get, audit, comments, and a process-model actor on that engagement return 404 for an actor whose userId is absent. Create stores the caller, not "Alex Morgan". A consultant participant can add a stakeholder with `functionUnits` and cannot write role `administrator`. Removing the last participant is 409 and the row stays.
- `ambiguous-signals` — OK. The outsider's list is 200 and simply lacks the engagement. The get is 404 `Engagement not found`, same detail as a missing id. An empty participant list does not make the row public. A missing bearer in required mode is still 401 because the actor is resolved before the membership read.
- `guards-must-be-able-to-fail` — OK. Administrator is not a bypass. `functionUnits` is stored and is not yet the edit scope. `X-OTS-Function-Units` still is. That is PB-048. There is no screen for adding a participant. The API is the control this slice adds.
- `channel-precedence` — OK for this slice. The bearer or demo actor id is what the record is compared to. The function-unit header is unchanged.

A database that already ran the old seed still has `user-consultant-1` and `user-stakeholder-1`. This change does not rewrite it. Fresh databases use `user-consultant` and `user-stakeholder`. Global process-model rows with no engagement id stay visible to a consultant. They are not an engagement.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one gate, child routes call the same userId check
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] n/a — no screen; participant writes are API
Group 6 · Signal integrity            [x] checked — list omission and 404 are different; 401 stays 401
Group 7 · Auth & session integrity    [x] checked — membership is userId on the participant record
```

Gates run: `pytest services/api/tests` (206 passed). `ruff check` on the touched API files passed.

## Pass 2 — findings: 0

Scope: PB-105 against this design, by reading the change in `engagements_router.py`, `export_router.py`, and the new `handoff_router.py`. The sign-off above is for this design's own work and is not repeated.

`handoff_router.py` carries `gate_engagement_access` on its router, as `export_router.py` does, so both files answer 404 to someone not on the engagement. The other two changes are a shared helper and two renames; no gate moved.

Run for this pass on 2026-12-30: 16 API test files that guard these designs, 185 passed; ruff 0.15.20 check and format clean. Not checked by CI.
