---
status: active
scope:
  - services/api/process_router.py
  - services/api/agents_router.py
  - services/api/tests/test_process_state_stamp.py
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-123 — `ProcessStateModel` has a second, private construction site that sets no write stamp

## Problem

`ProcessStateModel` (`services/api/process_router.py:54`) is built in two
places:

| Site | Sets `updated_at` | Callers |
|------|-------------------|---------|
| `process_router.py:96` `_to_model` | yes, off the row | `GET`, `PUT …/xml`, `PATCH …/elements/{id}` (`:168, :215, :280`) |
| `agents_router.py:1437` `_process_state_model` | **no** | `POST /api/v1/agents/{eng}/{stream}/apply-bpmn-edit` (`:1745`) |

Plan S15 added the stamp as a save precondition and left the field
`str | None` **only** because of the second site (its comment at
`process_router.py:61-69` says so, and cites the copy at a line, `:1364`, that
has since moved). The column is `NOT NULL`
(`migrations/versions/fe20c1b639a4_initial_schema.py:75`, `db_models.py:96`).

**Measured** 2026-12-20 on `21e4674`, through `main.app` against the live
Postgres (TestClient, consultant headers), on a fresh engagement's `o2c`:

| Step | Reading |
|------|---------|
| `GET /api/v1/process/{eng}/o2c` | `updatedAt` `…05:55:56.643340+00:00` |
| `POST …/apply-bpmn-edit` (`rename` of the first task) | **200, `updatedAt: None`** |
| `GET` again | `updatedAt` `…05:55:56.715755+00:00` — the row's stamp did move |
| `PUT …` quoting the edit's `updatedAt` (`None`) as `expectedUpdatedAt` | **200** — no precondition, so last-write-wins |

So a client that keeps the reply of an applied AI edit and quotes it on its
next save has no protection against overwriting a newer save, which is the
defect S15 exists to stop. Today `process-workspace.tsx:356`'s
`handleAcceptStructureProposal` discards the reply and reloads, so nothing on
screen is wrong — it is one future reader away (`declared-vs-enforced`).

## Approach

1. **One builder, on the model:** `ProcessStateModel.from_row(row)`, a
   classmethod in `process_router.py`. `_to_model` is deleted and its three
   call sites call `from_row`; `agents_router.py`'s `_process_state_model` is
   deleted and `apply_bpmn_edit` calls `ProcessStateModel.from_row(state)`
   (already imported at `agents_router.py:56`). A classmethod rather than
   importing `_to_model` across modules: no private-name import, and the model
   owns how it is read off its row (`single-source-of-truth`).
2. **`updated_at` becomes required** (`str`, alias `updatedAt`). The reason it
   was optional is gone; the comment is replaced by one that says why it is
   required. A row without a stamp cannot exist (`NOT NULL`), so `from_row`
   cannot fail on real data; a construction that forgets it now fails
   validation instead of serialising `null`.
3. **The web type stays `updatedAt?: string`.** `ProcessState`'s comment
   gives the reason — a web client reading an API that predates the field
   (S15's `two-owners-two-cadences` window). Not this row's to close.
4. **Tests, `services/api/tests/test_process_state_stamp.py`:**
   - **contract, live DB** (the `test_process_xml_precondition.py` pattern):
     on a fresh engagement, `apply-bpmn-edit` returns a non-empty `updatedAt`
     that differs from the pre-edit stamp and equals the row's (`GET`); a
     `PUT` quoting the **pre-edit** stamp is **409**; a `PUT` quoting the
     edit's stamp is **200**;
   - **static, AST:** across every non-test `services/api/*.py`, exactly one
     call constructs `ProcessStateModel(...)`, and it is inside `from_row`;
     the sweep must have parsed the two routers (`test-that-cannot-fail`);
   - `ProcessStateModel.model_fields["updated_at"].is_required()`.

### Not done

- The web's `updatedAt?` (above).
- `process-workspace.tsx` still ignores the edit's reply and reloads; that is
  correct and unchanged.

## Pillars

- P1 applies — this record precedes the code; every edited path is checked with `pg._any(path, pg.design_scope(text))` before its edit.
- P2 applies — no new dependency; removes a duplicate rather than adding code. Every `ProcessStateModel(` construction and every caller of both builders found by grep (table above); KG impact run on the staged tree.
- P3 n/a — no new execution path, route or LLM call; one route's reply gains a field it already declared.
- P4 applies — tests written first and shown red (the edit's stamp is `None`; two construction sites; field not required); every assertion mutated to demand something false; source-side mutations: drop `updated_at` from `from_row`, restore a second builder, make the field optional again. Each confirmed by sha256 before and after, then restored.
- P7 applies — Pydantic V2 (`model_fields`, `ConfigDict`, a `classmethod` constructor); `apply_bpmn_edit` stays a sync `def` (no DB read on the event loop, PB-132's rule holds); ruff check and format.
- P8 n/a — no telemetry emitted or changed.
- P9 n/a — no orchestration.
- P10 n/a — no LLM call.
- P11 n/a — no untrusted content read; the stamp is server-written.
- P12 n/a — no credential touched.
- P13 applies — the precondition gets stronger on one more path; the S15 compatibility test (`test_no_precondition_still_saves`) is untouched and must stay green.
- P14 applies — no fixture pins the old `null`; the existing fake-session test of `apply-bpmn-edit` must still pass (its handler sets the stamp before building); the KG fixture rebuilt and committed if it moves; review-levers API count updated.
- P15 applies — "no stamp" stops being a legal reply: `from_row` cannot emit `updatedAt: null`, so a client can no longer mistake a missing stamp for "no precondition needed".
- P16 n/a — no fallback or repair path.

## Deviations

none

## Dependencies

none

## Levers

- `single-source-of-truth` / `no-copy-paste` — one builder, on the model; the private copy is deleted.
- `merge-the-right-copy` — the survivor is `_to_model`'s body, the one already correct (it sets the stamp).
- `declared-vs-enforced` — S15 declared every process-state reply carries a precondition; now every one does, and the field is required.
- `test-the-contract` — the live test reads the HTTP reply and proves the next save can quote it, rather than calling the builder.
- `test-that-cannot-fail` — the AST sweep must parse both routers and find the one builder.
- `grep-for-siblings` — every `ProcessStateModel(` in `services/api` listed; no third site.
- `two-owners-two-cadences` — the web type stays optional, with S15's reason.
- `docs-match-behaviour` — `process_router.py`'s comment no longer cites a stale line or the old reason.
