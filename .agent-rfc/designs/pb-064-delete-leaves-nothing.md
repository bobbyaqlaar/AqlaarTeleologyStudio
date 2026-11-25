---
status: active
scope:
  - services/api/engagements_router.py
  - services/api/fuseki_client.py
  - services/api/db_models.py
  - services/api/tests/test_engagement_delete.py
---
# A deleted engagement leaves nothing behind, and says so when it does

## Problem

R-18 in `docs/PRODUCT_BACKLOG.md`. The `except Exception: pass` half is already
fixed — a failed clear logs a warning with `exc_info` — so what remains is what
the log does not cover.

- **The seeds graph is never cleared.** `delete_engagement` loops `STREAM_TYPES`
  and clears `graph_uri(engagement_id, stream_type)`. `urn:ots:engagement:{id}:seeds`,
  which `FusekiClient.seeds_graph_uri` writes and `enrich_equivalent_seeds`
  reads, is left in the store for an engagement that no longer exists.
- **A custom stream's graph is never cleared.** The loop is the five generic
  types. An engagement can carry a custom stream (`origin: "custom"`, or an id
  `is_custom_stream_type` accepts), and its graph is not one of the five.
- **A failed clear is invisible to anyone but a log reader.** The engagement row
  is already committed as deleted, the endpoint returns 204, and nothing
  durable records which graphs were left behind, so no one can find them later.
- **`AgentScheduleRow` declares no `ondelete`.** The migration that creates
  `agent_schedules` does (`e1a2b3c4d5f6`, `ondelete="CASCADE"`); the model does
  not, so a `create_all` database gets a plain foreign key. `delete_engagement`
  also never deletes schedule rows: it deletes the other twelve
  engagement-scoped tables explicitly and leaves this one to the database. On a
  migrated database the cascade hides that; on a `create_all` database the
  delete would fail on the foreign key.

## Approach

- **Collect the graphs before the rows go.** While the session is still open,
  build the set of stream types from `STREAM_TYPES`, the engagement's
  `value_streams_config`, and its `ValueStreamRow`s, so a custom stream is
  included. Clear `graph_uri` for each, plus `seeds_graph_uri`.
- **Then ask the store what is left.** `FusekiClient.engagement_graph_uris`
  lists the dataset's named graphs and keeps those belonging to this
  engagement, so a graph whose stream row was already gone, or whose type
  nobody recorded, is still cleared. The listing query interpolates nothing:
  it selects every graph and the prefix match happens in Python, in
  `is_engagement_graph`, which is a pure function and the unit under test.
  The prefix ends in `:`, so `eng-1` does not match `eng-10`'s graphs.
- **Record what could not be cleared.** Each failure keeps its warning log, and
  after the loop a non-empty list of failures writes one
  `engagement.graphs_not_cleared` audit event naming them. `AuditEventRow` has
  no foreign key to engagements, so it survives the engagement it describes.
- The endpoint still returns **204**. The engagement is deleted and that is not
  reversible by the time Fuseki is touched, so a 5xx would tell the client the
  delete failed when it did not. The leftover is a cleanup fact, and it now
  lives in the audit trail where an operator can find it, rather than only in a
  log line. Discovery failing is itself a failure to record, so the deterministic
  set is still cleared when the listing cannot be read.
- **Delete schedule rows explicitly**, next to the other twelve tables, so the
  behaviour does not depend on which database built the schema. Separately, add
  `ondelete="CASCADE"` to `AgentScheduleRow.engagement_id` with the
  `sa_column` + `sa.ForeignKey` form already used by the template tables, so
  `create_all` matches the migration. The migrated schema already has that
  constraint, so no new migration: this closes a parity gap, it does not change
  a live database.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package.
- P3 gap — PB-103. No new span. Delete emits none today and this slice does not add the first.
- P4 applies — `test_engagement_delete.py` covers the seeds graph, a custom stream's graph, an orphan graph found only by listing, another engagement's graphs left alone, a failed clear still deleting the engagement and naming the graphs in an audit event, schedule rows removed, and the model declaring the cascade the migration declares. The prefix boundary is a pure unit test.
- P7 applies — Sync SQLModel session and `with get_session()`, `async` only where Fuseki is awaited, as the handler already is. Full type hints, no new dataclass model, no direct provider SDK call.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker. Schedule *rows* are deleted; no running job is cancelled, and none exists to cancel.
- P10 n/a — No LLM route.
- P11 applies — Graph names come from the store and from stored config, and nothing is interpolated into the listing query. The prefix test happens in Python on the returned strings.
- P12 applies — No secret. Fuseki credentials stay with the client, and no audit detail carries one.
- P13 applies — No gate or test weakened. The delete still requires consultant through `ConsultantDep` and still goes through the membership gate.
- P14 n/a — No fixture re-pin.
- P15 applies — "Deleted, and everything cleared" and "deleted, these graphs remain" are different facts and are recorded differently. A 204 no longer implies the store is clean; the audit trail says when it is not.
- P16 applies — A clear that fails leaves a named, durable record to clean up from, and the engagement delete itself is not retried or half-rolled-back.

## Deviations

none

## Dependencies

none

## Levers

- `when-the-fallback-fails` — Clearing by a fixed list of five was the fallback. The store is asked what it actually holds, and the deterministic set is still cleared when the listing cannot be read.
- `failure-mode-visibility` — A graph left behind is named in an audit event, not only in a log line nobody reads.
- `grep-for-siblings` — Every engagement-scoped table was listed and checked against the delete. `AgentScheduleRow` was the only one missing; `AuditEventRow` is deliberately kept.
