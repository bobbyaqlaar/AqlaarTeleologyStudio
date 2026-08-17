# Engagement Config Edit UI (Units + Streams) — Design Spec

**Date:** 2026-08-17  
**Status:** Implemented  
**Backlog:** PB-023 (engagement-level edit UI for functionUnits / valueStreams config)  
**Builds on:** Industry profiles (`data/profiles/*.json`); engagement JSONB `function_units` + `value_streams_config` (Alembic `c4e7a1b9d2f0`); seed-at-create in `engagements_router`  
**Deferred:** Hard-delete of loaded streams and cascade wipe of process/ontology data (danger zone later)

---

## Goal

Let consultants **edit** an engagement’s function-unit subset and value-stream set (labels, order, membership) after create — without destroying workshop data when a stream is removed from the active set.

---

## Locked decisions

| Decision | Choice |
|----------|--------|
| Editable | Function units + streams + labels + order |
| Soft-remove | Stream `enabled: false` — keep `ValueStreamRow` + process/ontology/BPMN |
| Hard-delete | **Out of this slice** (later danger zone) |
| Function units | Ordered subset of fixed library (`FUNCTION_UNIT_IDS` / `FUNCTION_UNIT_LIBRARY`) |
| Streams | `{ type, label, enabled }`; type from known catalog / profile; open string allowed where profiles already allow |
| Auth | Consultant for PATCH; any actor may read via existing GET engagement |
| Industry slug | **Not** editable here (change industry = out of scope) |
| Baselines | Soft-disable does **not** unload baselines; data remains |

---

## Data model

### `engagements.value_streams_config` (JSONB)

Each entry:

```json
{ "type": "o2c", "label": "Order to Cash", "enabled": true }
```

- Missing `enabled` → treat as `true` (backward compatible with existing profiles).
- Soft-remove sets `enabled: false`; does not delete Postgres `value_streams` / `process_states` / Fuseki graphs.

### `engagements.function_units` (JSONB)

Ordered list of unit id strings. Must be non-empty subset of library.

### `value_streams` table

- Unchanged schema.
- On **add** stream type not yet present: create `ValueStreamRow` (baseline unloaded).
- On soft-remove: **no** row delete.

---

## API

### `PATCH /api/v1/engagements/{id}/config`

**Auth:** Consultant.

**Request:**

```json
{
  "functionUnits": ["sales", "finance", "..."],
  "valueStreams": [
    { "type": "o2c", "label": "Order to Cash", "enabled": true },
    { "type": "p2p", "label": "Procure to Pay", "enabled": false }
  ]
}
```

**Validation:**

- `functionUnits`: non-empty; every id ∈ library; no dupes (last wins or 422).
- `valueStreams`: ≥1 with `enabled: true`; `type` non-empty; labels non-empty trimmed; no duplicate types.
- Reject unknown function unit ids with 422.

**Behavior:**

1. Upsert `function_units` + `value_streams_config` on engagement.
2. For each stream in payload with `enabled: true` (or any present type): ensure `ValueStreamRow` exists for that type.
3. Soft-disabled types: leave existing rows/data alone.
4. Audit log config change.
5. Return full `EngagementModel` (same shape as GET).

### Read path

`GET /engagements/{id}` (and list): include `enabled` on each stream in response (derive from config; default true). Prefer exposing config on engagement model:

- `functionUnits` (as today)
- `valueStreamConfig` or enrich `valueStreams[]` with `enabled` + `label` from config

**Locked preference:** Enrich each `valueStreams[]` item with `label` (from config) and `enabled` (default true). Keep `valueStreamConfig` optional mirror if already typed on web.

---

## UI

Engagement overview **Config** panel (consultant edit; others read-only):

1. **Function units** — ordered checklist / drag reorder from library; must leave ≥1 checked.
2. **Value streams** — list with label input, reorder, enable toggle; **Add stream** from catalog of standard types not yet in list.
3. **Archived** — disabled streams shown in collapsed section with **Re-enable**.
4. Copy: “Turning a stream off hides it from the workshop; process and ontology data are kept. Permanent delete is not available yet.”
5. Save → PATCH; toast success/error.

Stakeholder: view-only (no Save) or hide panel actions via `canEditAll`.

---

## Product rules (workshop safety)

| Action | Allowed |
|--------|---------|
| Rename stream label | Yes |
| Reorder streams / units | Yes |
| Add stream type | Yes (creates unloaded stream row) |
| Disable loaded stream | Yes (soft) |
| Hard-delete stream + BPMN | No (later) |
| Change industry | No |

Warn (non-blocking toast) if disabling a stream with `baselineLoaded` — still allowed.

---

## Out of scope

- Hard-delete / cascade wipe  
- Changing `industry` on engagement  
- Auto load baseline on add  
- Editing profile JSON on disk  
- Migrating historical config to force `enabled` key (read-time default is enough)

---

## Done when

- [ ] PATCH config endpoint + validation + audit  
- [ ] GET engagement exposes `enabled` (and labels) for streams  
- [ ] Soft-disable keeps process data  
- [ ] Overview Config UI: units + streams + archived re-enable  
- [ ] UserManual + SPECS note; PB-023 archived  
- [ ] Basic API tests: validation, soft-disable preserves rows
- [x] PATCH config endpoint + validation + audit  
- [x] GET engagement exposes `enabled` (and labels) for streams  
- [x] Soft-disable keeps process data  
- [x] Overview Config UI: units + streams + archived re-enable  
- [x] UserManual + SPECS note; PB-023 archived  
- [x] Basic API tests: validation, soft-disable preserves rows

**Completed:** 2026-08-17

---

## Spec self-review

- Soft vs hard delete locked; hard deferred.  
- No TBD on API shape.  
- Backward compatible `enabled` default.  
- Industry change explicitly out.
