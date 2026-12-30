# Review — pb-064-delete-leaves-nothing

Design: `.agent-rfc/designs/pb-064-delete-leaves-nothing.md`

**Files:** `services/api/engagements_router.py`, `services/api/fuseki_client.py`, `services/api/db_models.py`, `services/api/tests/test_engagement_delete.py`.

## Pass 1 — findings: 2

- `when-the-fallback-fails` — OK. Clearing no longer depends on a fixed list of five. The deterministic set (`STREAM_TYPES` plus the engagement's `value_streams_config` types plus its `ValueStreamRow` types) is cleared first, then the store is asked what it still holds under the engagement's prefix, so a custom stream, and a graph whose stream row was already gone, are both cleared.
- The red state was real, not a missing seam: 6 of 9 tests failed against `f31e451` — the seeds graph, the custom stream's graph, the orphan found only by listing, the audit event for a failed clear, the model cascade, and the prefix boundary. The three that passed were the guards (another engagement untouched, a clean delete writing no event, schedule rows going away via the migration's cascade).
- `grep-for-siblings` — Every engagement-scoped table in `db_models` was listed and checked against `delete_engagement`: ValueStreamRow, ProcessStateRow, CommentRow, ConnectorConnectionRow, ConnectorMappingRow, SolutionOptionRow, InitiativeRow, TeleologyRowDB, ActorRow, MethodRow, ProcessStepRow, ProcessGlobalRow are all deleted explicitly. `AgentScheduleRow` was the only one missing and is now deleted with them. `AuditEventRow` carries `engagement_id` with no foreign key and is deliberately kept, which is what lets the leftover event outlive the engagement it describes.
- **Parity verified by compiling the DDL, not by reading the model.** `CreateTable` for `agent_schedules` under the Postgres dialect now emits `FOREIGN KEY(engagement_id) REFERENCES engagements (id) ON DELETE CASCADE` and the index `ix_agent_schedules_engagement_id` — the same constraint and the same index name migration `e1a2b3c4d5f6` creates. The migrated schema already had the cascade, so no new migration: this closes the `create_all` gap only. `init_db()` runs migrations, so no behavioural test can reach that gap; `test_the_schedule_model_declares_the_cascade_its_migration_declares` reads the metadata instead, which is where the divergence lived.
- **Finding 1 — a graph could be reported twice.** A name that failed in the deterministic set and then came back from the listing was attempted again and appended to `failed` twice, so one stuck graph would appear twice in the audit detail. Fixed by tracking `attempted` rather than `cleared`, so each name is tried once whichever way it was found. Pinned by `test_a_graph_in_both_the_known_set_and_the_listing_is_reported_once`.
- **Finding 2 — a failed listing was being smuggled in as a graph name.** My first version appended `"<prefix>* (not listed)"` to the `graphs` list, which puts a non-URI in a list of URIs and makes "a graph would not clear" indistinguishable from "the store could not be read". `_clear_engagement_graphs` now returns `(failed, listed)` and the audit detail carries `graphs`, `listed` and `prefix` separately. Pinned by `test_a_store_that_could_not_be_listed_is_not_reported_as_clean`, which also asserts the names it did know were still cleared.

## Pass 2 — findings: 0

- Both fixes hold. 266 API tests pass, 11 in this file. `ruff check` and `ruff format --check` clean on all four files at the pinned 0.15.20.
- P11 re-checked on the new query: `list_graph_uris` interpolates nothing — it selects every named graph and the prefix match happens in `is_engagement_graph`, in Python. An engagement id cannot reach SPARQL through this path. The prefix ends in `:`, so `eng-1` does not claim `eng-10`'s graphs, which the pure unit test pins in both directions along with a thesaurus graph and an empty string.
- The 204 is deliberate and is stated in the handler's docstring: by the time Fuseki is touched the engagement is committed as deleted, so a 5xx would report a delete that did not fail. The leftover is now durable in the audit trail instead of only in a log line.
- `_stream_types_to_clear` runs as the first statement after `_get_or_404`, before any row is deleted, so the config and stream rows are still readable. The delete still requires consultant via `ConsultantDep` and still passes the membership gate.
- `ruff format` had collapsed an unrelated list comprehension in `get_progress` (the file was not format-clean before this slice). Reverted, so the diff is the import plus the delete path and nothing else.

### Observed, not this slice

- **The seed-graph FK ordering surprise in my own harness, not the product.** Inserting an `EngagementRow` and an `AgentScheduleRow` in one flush raised `ForeignKeyViolation` on `agent_schedules_engagement_id_fkey`, although the metadata sorts `engagements` before `agent_schedules` and the foreign key is present. I did not chase it: a schedule row is only ever written for an engagement that already exists, so the seed now commits the engagement first, which is also closer to how the rows are really created. Recorded because the cause is not established, only sidestepped.
- **`graph_uri` interpolates an engagement id into SPARQL everywhere else in `fuseki_client`** — `clear_graph`, `graph_triple_count`, the seeds queries. This slice adds no new instance of that and removes none. Whether an engagement id can be crafted is a separate question from this finding, and the fix belongs with a pass over the client rather than inside a delete slice.
- `AuditEventRow.engagement_id` has no foreign key, so the audit trail keeps rows for engagements that no longer exist. That is the documented intent ("Audit events are kept"), and it is what this slice relies on.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one clear helper, one prefix predicate shared by the client and the test
Group 2 · Quality / safety            [x] checked — nothing interpolated into the new query; each graph attempted once
Group 3 · Architecture / hygiene      [x] checked — no new package, no new migration, model now matches the migration
Group 4 · Process                     [x] checked — PB-064 archived, R-18 closed with a dated sentence
Group 5 · Intuitive UI                [n/a] — no screen; delete still answers 204
Group 6 · Signal integrity            [x] checked — "nothing failed" and "nothing was listed" are separate fields; 204 no longer implies a clean store
Group 7 · Auth & session integrity    [x] checked — ConsultantDep and the membership gate unchanged
```

Gates run: `uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests` (266 passed), `ruff check` / `ruff format --check` (clean). `cd apps/web && npm test` not affected by this slice and not re-run for it.

Not run: Playwright E2E. Delete was **not** clicked and no live Fuseki was used: ports 3001 and 8000 did not answer, and the graph calls are exercised through a fake that records what was asked and can refuse it. What a real Fuseki does with `CLEAR SILENT` on a graph that does not exist is therefore not covered here. GitHub has not run this `main`.

## Pass 3 — findings: 0

Scope: PB-105 against this design, by reading the change in `engagements_router.py`. The sign-off above is for this design's own work and is not repeated.

The change is one import and three lines in `get_progress`. The delete path is untouched. The handoff stores no file, graph or row of its own except the audit event, which is meant to outlive the engagement.

Run for this pass on 2026-12-30: 16 API test files that guard these designs, 185 passed; ruff 0.15.20 check and format clean. Not checked by CI.
