# Review — pb-096-evidence-slice-2

Design: `.agent-rfc/designs/pb-096-evidence-slice-2.md`
Architecture: `.agent-rfc/designs/pb-083-evidence-architecture.md`

**Files:** `evidence_contract.py`, `evidence_tabular.py`, `evidence_event_shared.py`, `evidence_event_log.py`, `evidence_xes.py`, `evidence_kpi.py`, `evidence_schema.py`, `evidence_samples.py`, `evidence_router.py`, `db_models.py`, `migrations/versions/r120f2e3d4c5_evidence_sections.py`, and four test files.

## Pass 1 — findings: 2

- `parameterize-dont-clone` — OK. `evidence_tabular.read_csv_rows` owns the byte cap, the row cap, header matching, the short-row refusal and blank-row skipping for all four tabular adapters, and `evidence_event_shared.build_event_document` owns the ordering, case anonymisation and stamping for both event-log adapters. The caps and header rules are tested once, in `test_evidence_tabular.py`, instead of four times.
- **The slice 1 refactor kept its tests.** `evidence_event_log.py` lost 139 lines to the shared modules, and all 17 of its existing tests pass unchanged — including the exact refusal wording ("row 3", "activity", the byte limit). That was the point of refactoring it rather than leaving a fifth copy of the rules.
- `validate-on-the-receiving-side` — OK per format. XES: a `DOCTYPE` is refused before `fromstring` is reached, so no DTD is processed and no entity expanded; a non-`log` root, a missing `concept:name` on a trace or event, an unreadable `time:timestamp`, and a trace with no events each refuse and name the trace and event position. KPI: a non-numeric value, a blank metric and a filled-but-unreadable period each refuse by row. Schema: a `nullable` that is neither true nor false refuses rather than being guessed. Samples: an overlong value refuses rather than truncating.
- P15 held in three places worth naming: a KPI with `value,0` keeps a **measured zero** (`test_a_measured_zero_is_kept`); a blank period is `None` rather than a guessed date; a blank `nullable` is `None`, not `False`. "Not stated" and "stated as zero/false" stay apart.
- `summary()` now reports only the sections a document carries, so a KPI snapshot shows `{"metrics": 1}` and not `{"events": 0, ...}`, which would read as a measured zero for a section that was never there.
- Redaction is recorded as `declared_by_uploader` and nothing in the code inspects a value. `test_the_redaction_claim_is_recorded_as_declared` and `test_an_event_log_snapshot_carries_no_redaction_claim` pin both sides, so an absent claim is not read as "not redacted".
- **Parity and the migration were both exercised, not assumed.** `create_all` emits `ON DELETE CASCADE` and the matching index name for all three new tables; the model has `stream_type` nullable and `redaction` present; `r120f2e3d4c5` is the single head; and `upgrade head` → `downgrade -1` → `upgrade head` all ran clean against a scratch database.
- **Finding 1 — the findings endpoint would have lied about a non-event-log snapshot.** This is the defect the design predicted: slice 1's handler compared the snapshot's activities with the process, and a KPI, schema or samples snapshot has none, so it would have answered "every step is missing in the system" — a claim about the client's process that a KPI file does not make. Fixed with two explicit refusals (no event log; no stream to compare against) and pinned by `test_a_kpi_snapshot_is_not_reported_as_every_step_missing` and `test_a_snapshot_with_no_stream_says_so_rather_than_comparing`.
- **Finding 2 — the compatibility window was asserted in prose and not tested.** The design claims a stored `1.0` snapshot stays readable. The only version assertion was on a *newly written* document, which legitimately became `1.1`, so changing that assertion would have "fixed" the test without testing the claim. Added `test_a_stored_1_0_snapshot_is_still_readable`, which inserts a `1.0` row directly and asserts it reads back as `1.0` with the event section populated, the three new sections empty, no redaction claim, and the matcher still working on it.

## Pass 2 — findings: 0

- Both fixes hold. 365 API tests pass, 99 of them across the five evidence files (17 event-log CSV, 14 XES, 30 tabular and the three adapters, 12 conformance, 26 store). `ruff check` is clean across all of `services/api`, `ruff format --check` clean on every file in this slice, and the diff carries no unrelated reformatting.
- XES reuses slice 1's storage and conformance matcher untouched — `test_an_xes_snapshot_gets_conformance_like_a_csv_one` runs the same endpoint over an XES snapshot. That is the contract doing its job: a second format reached the matcher without the matcher changing.
- `_store` is one path for every adapter, so a new file kind cannot store its provenance differently from the others, and the audit detail now also records `contractVersion` and `redaction`.
- Cross-engagement reads stay closed on the new endpoint too (`test_another_engagements_snapshot_cannot_be_read`), and all four new uploads are consultant-gated (`test_a_stakeholder_cannot_upload_any_of_the_file_kinds`).
- Every new section cascades with its snapshot and its engagement, checked through the real DELETE in `test_every_section_dies_with_the_engagement` rather than by reading the constraint.
- The downgrade refuses rather than deleting: a snapshot with no `stream_type` cannot go back into a `NOT NULL` column, and destroying evidence to tidy a schema is not a trade this migration makes, so it raises and says what to do instead.

### Observed, not this slice

- **`.xlsx` is not read.** A KPI "spreadsheet" must be exported to CSV first, because `openpyxl` is not a dependency and this slice adds none. That is a real limitation for a consultant holding a workbook, and adding the dependency is an owner-visible decision rather than something to slip in.
- **No matcher for metrics, schema or samples.** Verified in the model rather than assumed: `TeleologyRowDB` holds `goals`, `gaps`, `ambitions`, `org_ambitions` and `objectives`, and an objective is `{"statement": "<free text>"}`. There is no measure with a name, a unit or a target, so matching "Order cycle time 4.2 days" to "Ship within SLA for 95% of standard orders" is semantic work on prose — slice 4 — and it first needs a product decision about introducing a measure to teleology. Schema against ontology classes needs graph reads and the same layer. So KPI, schema and sample evidence is stored, listed and readable, and produces no findings yet.
- **`defusedxml` is not used.** What protects the XES path is refusing a `DOCTYPE` outright plus the byte cap, and `ElementTree` resolving no external entities. That is sound for the billion-laughs and XXE classes, but it is a hand-rolled defence rather than a hardened parser; if XML sources multiply, the dependency is worth revisiting.
- **Still no UI**, no triage actions, and no connector change. PB-083 and PB-096 both stay Open; this is slice 2 of six.
- The slice 1 review's per-file test counts were wrong (it said 18 adapter / 11 conformance; the real split is 17 / 12, total 42 unchanged). Corrected in that record with a dated note rather than silently edited.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one tabular reader and one event-document builder for four adapters; slice 1 refactored onto them, not duplicated
Group 2 · Quality / safety            [x] checked — DOCTYPE refused, caps everywhere, refusals name the row and echo no cell, no truncation of evidence
Group 3 · Architecture / hygiene      [x] checked — no new package; adapters import no artefact model; migration run up, down and up; create_all parity compiled
Group 4 · Process                     [x] checked — PB-083/PB-096 stay open with a dated note; nothing archived; slice 1 review's count corrected
Group 5 · Intuitive UI                [n/a] — no screen in this slice; the triage ground is slice 5
Group 6 · Signal integrity            [x] checked — measured zero kept; blank period and blank nullable are None, not guesses; "no event log" ≠ "every step missing"; declared redaction labelled as declared
Group 7 · Auth & session integrity    [x] checked — consultant gate on all four uploads, membership gate on the router, cross-engagement 404 on both reads
```

Gates run: `uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests` (365 passed), `ruff check services/api/` and `ruff format --check` (clean), migration upgraded, downgraded and upgraded again against a scratch database.

Not run: `cd apps/web && npm test` — this slice touches no web file. Playwright E2E not run. Nothing was clicked: there is no screen, and 3001 and 8000 did not answer. GitHub has not run this `main`.
