# Review — pb-096-evidence-slice-1

Design: `.agent-rfc/designs/pb-096-evidence-slice-1.md`
Architecture: `.agent-rfc/designs/pb-083-evidence-architecture.md`

**Files:** `services/api/evidence_contract.py`, `services/api/evidence_event_log.py`, `services/api/evidence_conformance.py`, `services/api/evidence_router.py`, `services/api/db_models.py`, `services/api/main.py`, `services/api/migrations/versions/q110e1d2c3b4_evidence_store.py`, and three test files.

## Pass 1 — findings: 2

- `validate-on-the-receiving-side` — OK. The adapter requires `case`, `activity`, `timestamp`, caps bytes and rows, and refuses on a blank case, a blank activity, an unparseable timestamp or too few columns, naming the row. No alias guessing and no silent drop. 18 adapter tests.
- `failure-mode-visibility` — OK, and tested at the endpoint as well as the unit: a refusal is 422 and `test_a_half_readable_file_stores_nothing` asserts no snapshot row exists afterwards, so a partial parse is never a snapshot.
- `single-source-of-truth` — OK. Conformance reads the stored snapshot and the stored process; it calls no source and takes no live sample.
- P15 held where it is easiest to get wrong: **no process is not every step missing.** `test_no_process_is_nothing_to_compare_not_every_step_missing` pins `compared: false`, empty findings, empty summary and a reason. PB-073's lesson applied before it could become a defect.
- P11 held on the stored data: `test_a_stored_snapshot_keeps_no_real_case_id` reads the rows back out of Postgres and asserts `ORD-` appears in none of them. `test_a_refusal_carries_no_file_content` pins that an error message does not echo a cell back, since the file is client data and the message reaches a screen.
- Every deterministic finding carries `matcher: "exact"` and confidence `1.0`, asserted at both levels, so slice 4's semantic candidates cannot be confused with a rule. `test_a_synonym_is_not_a_match_in_this_slice` records the current boundary rather than leaving it implied.
- **Parity checked by compiling the DDL, not by reading the models** — the mistake PB-064 had to repair after the fact. `create_all` emits `ON DELETE CASCADE` on both foreign keys (`evidence_snapshots.engagement_id` → engagements, `evidence_events.snapshot_id` → snapshots) and the same two index names the migration creates.
- **The migration was run, not just written.** Against a scratch database: `upgrade head` → `downgrade -1` → `upgrade head` all clean, and `q110e1d2c3b4` is the single head (no branch against `p100a1b2c3d4`).
- **Finding 1 — the snapshot list had no stable order.** `order_by(created_at.desc())` alone leaves two uploads in the same instant in an arbitrary order, and `now_iso()` is not guaranteed to separate them. Fixed with `id.desc()` as a tiebreak.
- **Finding 2 — the architecture record contained a false claim about this slice.** It said slice 1 would "immediately let apply stop re-calling the system". It does not and could not: apply re-samples because nothing stored answers for a connector, and that needs the Salesforce and Jira adapters to emit Evidence v1 (slice 3). The claim was wrong when I wrote it, not descoped here. Corrected in the record in this commit, marked as a correction rather than quietly edited.

## Pass 2 — findings: 0

- Both fixes hold. 308 API tests pass, 42 of them new (17 adapter, 12 conformance, 13 store — corrected 2026-12-01 from "18 adapter, 11 conformance", which was miscounted here; the total of 42 was right). `ruff check` and `ruff format --check` clean on all ten files at the pinned 0.15.20, with no unrelated reformatting in the diff.
- The ordering within a case is deterministic: rows sort by `(case, timestamp, position in file)`, so equal timestamps keep file order, and `test_equal_timestamps_keep_the_order_of_the_file` and `test_rows_out_of_order_are_sorted_within_the_case` pin both directions.
- The row cap is checked before a row is appended, so a file of exactly `MAX_CSV_ROWS` is accepted and one more is refused with the limit in the message.
- `upload_event_log` is a sync `def` on purpose: FastAPI runs it in a threadpool, so parsing a large file does not block the event loop, and the handler needs no `await`.
- Cross-engagement reads are closed: `snapshot_findings` requires `snapshot.engagement_id == engagement_id`, so another engagement's snapshot id is 404 rather than readable (`test_another_engagements_snapshot_is_not_found_here`). The membership gate already 404s a non-member (`test_a_non_member_cannot_see_the_evidence`).
- Immutability is real, not just stated: there is no update or delete endpoint, and `test_a_re_upload_is_a_new_snapshot` shows a second upload gets a new id and a new extract id rather than overwriting provenance.
- Deleting the engagement takes the evidence with it, through the cascade and not through a list in `delete_engagement` that could fall out of date — `test_deleting_the_engagement_takes_its_evidence` runs the real DELETE and checks both tables. That is the PB-064 failure mode avoided by construction.
- `_engagement_or_404` duplicates a guarantee the membership gate already gives. Kept deliberately: `connectors_router._ensure_state` does the same, so removing it here would make the two routers disagree about whether a handler may assume the gate ran.

### Observed, not this slice

- **No UI.** A read-only list has no screen, and the triage ground is slice 5, so nothing here is visible to a consultant in the browser yet. The endpoints are the deliverable. Worth being plain about: this slice adds no user-facing behaviour.
- **PB-083 and PB-096 both stay Open.** Slice 1 of six. PB-096 names XES, KPI spreadsheets, schema exports and redacted samples, and asks that triage work from files end to end; this delivers the CSV adapter and deterministic findings only.
- **A CSV cell beginning `=` is stored as written.** That matters only if evidence is ever re-exported to a spreadsheet, which nothing does today — `export_router` does not touch these tables. A later export slice has to neutralise it; recorded so it is a known cost rather than a surprise.
- **Case-identifier traceback is now impossible by design.** Conformance needs the grouping, not the identity, so the adapter drops the source's case id. If a consultant later needs "which cases deviated", that is a deliberate decision about storing identifiers under a retention policy, not something to add by reflex.
- Findings are computed on read and not stored, so a large snapshot recomputes on every request. Fine at this size; persistence belongs with triage, where a decision about a finding needs somewhere to live.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one contract, one adapter, one pure matcher; no copy of the connector sampler
Group 2 · Quality / safety            [x] checked — stdlib csv, caps, no eval, refusals name the row and echo no cell
Group 3 · Architecture / hygiene      [x] checked — no new package; adapter imports no artefact model; migration run up and down
Group 4 · Process                     [x] checked — PB-083/PB-096 stay open with a dated progress note; nothing archived
Group 5 · Intuitive UI                [n/a] — no screen in this slice; the triage ground is slice 5
Group 6 · Signal integrity            [x] checked — "nothing to compare" ≠ "every step missing"; every rule says it is a rule, at confidence 1.0
Group 7 · Auth & session integrity    [x] checked — consultant gate on the upload, membership gate on the router, cross-engagement snapshot 404
```

Gates run: `uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests` (308 passed), `ruff check` / `ruff format --check` (clean), and the migration upgraded, downgraded and upgraded again against a scratch database.

Not run: `cd apps/web && npm test` — this slice touches no web file. Playwright E2E not run. Nothing was clicked: there is no screen to click, and 3001 and 8000 did not answer. GitHub has not run this `main`.

## Pass 3 — findings: 0

Scope: PB-105 against this design, by reading the change in `main.py`. The sign-off above is for this design's own work and is not repeated.

One import and one `include_router`. `evidence_router` is still mounted; the new paths (`handoff.pdf`, `initiatives.csv`) do not overlap its own.

Run for this pass on 2026-12-30: 16 API test files that guard these designs, 185 passed; ruff 0.15.20 check and format clean. The evidence tests were not in that selection. Not checked by CI.
