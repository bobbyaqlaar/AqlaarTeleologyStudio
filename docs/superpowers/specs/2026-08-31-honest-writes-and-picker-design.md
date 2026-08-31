# Honest writes and concept picker — Design Spec

**Date:** 2026-08-31  
**Status:** Draft for review (design approved in chat; this file is the written lock)  
**Follows:** `docs/superpowers/specs/2026-08-30-honest-load-and-stream-owner-design.md`  
**Does not start:** PB-001. Does not flip default `OTS_AUTH_MODE`.

---

## Goal

No in-memory sample data, and no silent empty list, when an HTTP request failed. Reads already on that rule stay. This slice extends it to leftover **writes**, leftover **extras** that used `tolerateNonAuth`, and the **concept picker**.

---

## Locked decisions

| Decision | Choice |
|----------|--------|
| Remaining `withApiFallback` in `lib/services/*` and `engagementConfigService.update` | **Remove.** Those methods call `apiFetch` only. Throw on 401/403 and on 5xx / unreachable. |
| Write failure in the UI | **Surface an error. Do not pretend the save worked.** No full named-state card on every button unless that surface already has one. Existing error strings / banners stay. Silent `catch {}` on a mutation is a defect. |
| Concept picker | Nested **Sign in required** and **Couldn't load** like Thesaurus (`AuthRequiredState` / `LoadFailedState`). Not muted one-line copy only. Not a closed dropdown that looks like no matches. |
| `tolerateNonAuth` in production call sites | **Remove.** A failed extra request fails the parent `runWorkspaceLoad` so the page shows Couldn't load. Keep the helper in `workspace-load.ts` (tests stay). |
| Copy | Keep “Couldn't load…”, “Sign in required”, “No comments yet”, “No engagements yet”. |
| Look | Do not restyle tokens or named-state cards. Compose existing frames. |

---

## Problem (current)

Honest-load made list/get/progress/comment **list** throw. These still succeed on a failed request by returning the mock store or `[]` / `null`:

| Call | Today on 5xx |
|------|----------------|
| `engagementService.create` / `delete` | Mock engagement |
| `streamService.loadBaseline` | Mock `baselineLoaded: true` |
| `engagementConfigService.update` | Mock config |
| Process save / element patches / comment add-resolve / gap analyze | Mock process or comment |
| Teleology row get/update/add/status | Mock row |
| Review `listOptions` / `listInitiatives` | `[]` |
| Workshop extras (ontology graph, comments, reality, teleology) | `null` / `[]` |
| Process workspace teleology + gap extras | `null` / `[]` |
| Ontology workspace teleology extra | `null` |
| Create-engagement industry list | `null` |
| Process-model BPMN xml extra | `null` |

Concept picker: 401 is tiny muted “Sign in required”. Any other failure clears results and closes the menu — same look as “type more” / no hits. Thesaurus already has a nested Sign-in card and an error string.

---

## Services

Replace `withApiFallback(...)` with a bare `apiFetch` on:

- `engagementService.create`, `delete`
- `streamService.loadBaseline`
- `engagementConfigService.update`
- `processService` mutations (`saveXml`, element patches, suggestions) and `commentService.add` / `resolve` and `analyzeGaps`
- `teleologyService.getRow`, `updateRow`, `addFunctionRow`, `setStatusApi`
- `review-service` `setStreamApproval` and the two solutions extras inside `buildQueue`

Do not add mock-store writes on the success path except where the code already mirrors a successful API body into local caches (process `saveProcessState` after a **successful** fetch). If the fetch throws, do not touch the mock store.

`withApiFallback` stays exported for `tolerateNonAuth` and its unit tests. Production UI must not call `tolerateNonAuth`.

---

## UI

### Concept picker

`apps/web/components/process-model/concept-picker.tsx`:

- 401/403 → nested `AuthRequiredState` titled “Sign in required”.
- 5xx / unreachable → nested `LoadFailedState` titled “Couldn't load this workspace” (or “Couldn't load concepts” if we add a title prop only — prefer the existing default unless a one-line title already exists for comments-style specificity). Retry re-runs the last search if the query is still long enough.
- Empty successful search can stay a closed menu (that is a real zero).

Thesaurus already distinguishes auth vs error; do not restyle it. Optional: compose `LoadFailedState` nested instead of amber text if that is a one-line swap with the same copy contract. Default: leave Thesaurus error line; picker uses the named cards.

### Write callers

Grep every caller of the methods above. After throw:

- Create / delete: list or dialog already has error UI, or add a short error string. Do not insert a fake card into the list.
- Load baseline: stream grid must not show “Baseline loaded” unless the POST succeeded.
- Process save / tag / comment add: keep or add an error the user can see next to the control. Do not leave the canvas looking saved.
- Teleology approve/edit: same.
- Review queue: `buildQueue` throw → existing workspace Couldn't load.

Workshop, process extras, ontology extras, create-dialog baselines, process-model xml: drop `tolerateNonAuth`. The parent load fails → Couldn't load + retry.

Silent `catch {}` on workshop/process/ontology mutations: each must either rethrow into the load kind or set a visible error. Empty catch that continues as success is out of spec.

---

## Out of scope

- Live Jira/Salesforce (PB-001).
- Flipping default `OTS_AUTH_MODE`.
- Token / named-state **look**.
- BPMN canvas and matrix **cell editors** except their save/error wiring.
- Deleting `withApiFallback` / `tolerateNonAuth` from `workspace-load.ts`.
- New load kinds.

---

## Tests (contract, not grep-only)

Must fail if the service still returns mock or `[]` on 5xx:

- `engagementService.create` / `delete` 5xx throws.
- `streamService.loadBaseline` 5xx throws.
- `processService.saveXml` (or one representative mutation) 5xx throws.
- `commentService.add` 5xx throws.
- `teleologyService.updateRow` 5xx throws.
- `engagementConfigService.update` 5xx throws.

UI:

- Concept picker source: `AuthRequiredState` and `LoadFailedState` (or equivalent Couldn't load). No lone muted “Sign in required” as the only 401 UI.
- No production `tolerateNonAuth(` under `apps/web/components`.

`cd apps/web && npm test` stays the unit gate.

---

## Approve when

1. Unsigned required-mode (or stubbed 401) concept search shows Sign in, not a blank “no matches” menu.
2. Failed concept search (5xx) shows Couldn't load, not a blank menu.
3. Load baseline while API down: stream does **not** flip to loaded; user sees an error.
4. Create/delete/save while API down: no new fake engagement / no fake saved BPMN; user sees an error.
5. Workshop (and other former `tolerateNonAuth` parents) with API down: Couldn't load, not a half-empty successful workshop.

---

## Self-review

- No TBD. Writes throw; UI must not look saved. Picker uses named cards.
- `tolerateNonAuth` production call sites are in scope; the helper file is not deleted.
- Review extras `[]` are in scope (they made missing solutions look like none).
- Does not flip auth or start PB-001.
