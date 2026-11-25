# Review — pb-076-connector-seed-race

Design: `.agent-rfc/designs/pb-076-connector-seed-race.md`

**Files:** `services/api/connectors_router.py`, `services/api/tests/test_connectors_first_visit.py`.

## Pass 1 — findings: 0

- `out-of-order-and-repeated` — OK. Both orders end with one seeded set. The winner inserts and commits; the loser reads nothing, inserts, collides on `connector_connections_pkey`, rolls back, re-reads, and returns. Row counts after the loser's attempt equal the counts after the winner's, so no duplicate mapping is written — the seed is one transaction, so the collided attempt leaves nothing behind.
- `failure-mode-visibility` — OK. The recovery is conditional: `IntegrityError` with no rows behind it is still raised, which `test_an_integrity_error_with_no_rows_behind_it_still_raises` pins by blinding every `_has_state` call. The guard is not a blanket `except`.
- **The red state was verified, not assumed.** With the recovery temporarily replaced by an unconditional `raise`, the two race tests fail with `sqlalchemy.exc.IntegrityError (psycopg.errors.UniqueViolation) duplicate key value violates unique constraint "connector_connections_pkey"` — the production fault. Restored, all six pass. The first red run (before `_has_state` existed) only proved the seam was missing, which is why that second check was run.
- Checked by reading all six call sites, not assumed: `_ensure_state(session, engagement_id)` is the first statement inside `with get_session() as session:` at lines 337, 357, 391, 418, 492, and 610. No caller has a pending write that the `session.rollback()` could discard, and each re-reads afterwards in the new transaction. `test_the_loser_can_still_read_the_rows_it_did_not_write` covers that follow-on read, which is what `list_connections` does.
- The engagement 404 stays ahead of the seed: `test_an_unknown_engagement_is_not_found_and_seeds_nothing` asserts 404 and zero rows.
- `no-redundant-artifacts` — The `existing` local is gone and `_has_state` uses `.first()` rather than materialising every row to test for any.
- A foreign-key `IntegrityError` (engagement deleted mid-request) leaves no rows, so it re-raises rather than reporting a seeded workspace.
- P12 re-checked in the diff: no credential, token, or instance URL beyond the existing non-secret `DEFAULT_INSTANCE_URLS`.

### Observed, not this slice — needs an owner decision

- **`grep-for-siblings` — `services/api/process_router.py:89` has the same shape.** `_ensure_state(session, engagement_id, stream_type)` does `session.get(ProcessStateRow, (engagement_id, stream_type))`, and on a miss `session.add(row)` then `session.commit()` with no recovery, so two concurrent requests for the *same* engagement and stream would collide on `process_state_pkey` exactly as the connectors rows did. I did **not** fix it: `process_router.py` is outside this design's scope, and the edit would be an out-of-scope change in a gated path. I also could not find a page that fires two concurrent GETs for the same engagement and stream — the four `Promise.all` sites that touch process state (`ontology-workspace.tsx:134`, `workshop-workspace.tsx:107`, `connectors-workspace.tsx:83`, `process-model-workspace.tsx:131`) each issue at most one process-state read per stream — so unlike PB-076 there is no reproduced user path, only two tabs, a double navigation, or two API workers. Recorded here rather than given a new backlog id, which is the owner's call.
- `_has_state` reads connection rows only, so an engagement whose mapping rows were all removed would have `DEFAULT_MAPPINGS` re-seeded on the next GET. No mapping-delete endpoint exists today (the router has no `@router.delete`), so this is unreachable rather than broken.
- The unhandled-500-has-no-CORS-header half of R-29's third bullet is untouched. This slice removes the error that was hitting it; it does not make other unhandled 500s legible to the browser.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one named check used on both sides of the commit; the sibling in process_router is recorded, not copied
Group 2 · Quality / safety            [x] checked — narrowed to IntegrityError, conditional re-raise, bare `raise` keeps the original traceback
Group 3 · Architecture / hygiene      [x] checked — no new package; sync session and `with get_session()` as the rest of the router
Group 4 · Process                     [x] checked — PB-076 archived, R-29 closed with a dated sentence
Group 5 · Intuitive UI                [x] checked — the first visit no longer needs a reload
Group 6 · Signal integrity            [x] checked — a lost race returns the seeded state; an integrity failure with no rows is still a failure
Group 7 · Auth & session integrity    [x] checked — the membership gate and the engagement 404 are unchanged and still precede the seed
```

Gates run: `uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests` (246 passed), `cd apps/web && npm test` (168 passed, unaffected), `ruff check` and `ruff format --check` on both files with the pinned 0.15.20 (clean).

Not run: Playwright E2E. The connectors page was **not** clicked — 3001 and 8000 did not answer, and this slice did not stand up the API and web to open a first visit in a browser. The race is covered at the seed level against a real Postgres database. GitHub has not run this `main`.
